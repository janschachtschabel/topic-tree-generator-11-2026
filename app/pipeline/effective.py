"""Fill omitted request settings: sent values first, then `current_tree.generation` (refine), then the named preset,
then neutral or input-driven guidelines.

Guidelines ("Gestaltungs- und Ordnungskriterien für Themenbäume"):
- Without explicit width on input-driven requests (`document`, `contents`, `folders`, or `topic` with structure items),
  width follows the input up to the operator's cap (`2..MAX_NODES_PER_LEVEL`, default `20`).
- Pure `topic` without explicit `shape`: the preset's shape if a preset is named, otherwise the neutral default of
  max 3 levels, 5–15 main topics, 3–8 children. Shapes for a target group (Kita: 2 levels and 5–10 main topics,
  adult education and organisations: 2 levels and 5–12) live in the bundled presets, not in keyword matches.
Every recommended default is clamped to the operator's hard caps (`MAX_TREE_DEPTH`, `MAX_NODES_PER_LEVEL`).
"""

from pydantic import BaseModel

from app.pipeline.inputs_block import folders_shape_tree
from app.pipeline.run_context import ExplicitShape
from app.presets import Preset, presets_in
from app.schemas.common import ItemUse, UseCase
from app.schemas.request_v2 import ChildRange, Frame, GenerationIn, MainRange, Shape, TopicTreeRequestV2
from app.settings import Settings
from app.vocab.labels import merge_labels

# Without a preset: no target group is assumed (formerly the rule for "Schule / Hochschule / default").
_NEUTRAL_SHAPE = Shape(depth=3, main_topics=MainRange(min=5, max=15), children=ChildRange(min=3, max=8))


def _clamp_main(low: int, high: int, cap: int) -> MainRange:
    capped_max = max(1, min(high, cap))
    return MainRange(min=max(1, min(low, capped_max)), max=capped_max)


def _clamp_children(low: int, high: int, cap: int) -> ChildRange:
    capped_max = max(2, min(high, cap))
    return ChildRange(min=max(2, min(low, capped_max)), max=capped_max)


def has_structure_inputs(req: TopicTreeRequestV2) -> bool:
    """True when structure is anchored in supplied documents, folders, or content items."""
    if req.use_case in {UseCase.document, UseCase.contents, UseCase.folders}:
        return True
    if folders_shape_tree(req):
        return True
    return any(ItemUse.structure in req.effective_use(item) for item in (req.items or []))


def explicit_shape(req: TopicTreeRequestV2, settings: Settings | None = None) -> ExplicitShape:
    """Which shape dimensions were explicitly constrained by the caller (or non-default generation)."""
    has_shape = "shape" in req.model_fields_set
    sent = req.shape.model_fields_set if has_shape else set()
    gen = req.current_tree.generation if req.current_tree else None
    gen_sent: set[str] = set()
    if gen and gen.shape is not None:
        gen_sent = set(gen.shape.model_fields_set)
        if has_structure_inputs(req):
            max_w = settings.max_nodes_per_level if settings else 20
            if (gen.shape.main_topics.min, gen.shape.main_topics.max) == (2, max_w):
                gen_sent.discard("main_topics")
            if (gen.shape.children.min, gen.shape.children.max) == (2, max_w):
                gen_sent.discard("children")
    active = sent | gen_sent
    return ExplicitShape(
        depth="depth" in active,
        main_topics="main_topics" in active,
        children="children" in active,
    )


def recommended_shape(req: TopicTreeRequestV2, settings: Settings | None = None, preset: Preset | None = None) -> Shape:
    """Recommended shape from the preset (or the neutral default) and the input kind, clamped to operator limits."""
    max_depth = settings.max_tree_depth if settings else 3
    max_width = settings.max_nodes_per_level if settings else 20

    base = _NEUTRAL_SHAPE
    # A preset's shape describes trees the service designs; documents, folders and contents bring their own structure.
    if preset is not None and preset.shape is not None and not has_structure_inputs(req):
        base = base.model_copy(update={name: getattr(preset.shape, name) for name in preset.shape.model_fields_set})
    depth = base.depth
    main_lo, main_hi = base.main_topics.min, base.main_topics.max
    child_lo, child_hi = base.children.min, base.children.max

    if has_structure_inputs(req):
        # Input-driven requests (e.g. a curriculum with 20 main areas) may use the full operator width ceiling.
        main_lo, main_hi = 2, max_width
        child_lo, child_hi = 2, max_width

    return Shape(
        depth=min(depth, max_depth),
        main_topics=_clamp_main(main_lo, main_hi, max_width),
        children=_clamp_children(child_lo, child_hi, max_width),
        extra_topics=base.extra_topics,
    )


def _clamp_shape(shape: Shape, settings: Settings | None) -> Shape:
    if settings is None:
        return shape
    return shape.model_copy(
        update={
            "depth": min(shape.depth, settings.max_tree_depth),
            "main_topics": _clamp_main(shape.main_topics.min, shape.main_topics.max, settings.max_nodes_per_level),
            "children": _clamp_children(shape.children.min, shape.children.max, settings.max_nodes_per_level),
        }
    )


def _complete_range[R: MainRange](sent: R, base: R) -> R:
    """A range with one bound sent takes the other from the base range, moved so the sent bound holds."""
    given = sent.model_fields_set
    if given >= {"min", "max"} or not given:
        return sent
    if given == {"min"}:
        return sent.model_copy(update={"max": max(base.max, sent.min)})
    return sent.model_copy(update={"min": min(base.min, sent.max)})


def _resolve_shape(
    req: TopicTreeRequestV2,
    merged: TopicTreeRequestV2,
    inherited: Shape | None,
    settings: Settings | None,
    preset: Preset | None,
) -> Shape:
    if "shape" not in req.model_fields_set:
        if inherited is not None:
            return _clamp_shape(inherited, settings)
        return recommended_shape(merged, settings, preset)

    sent = req.shape.model_fields_set
    rec = recommended_shape(merged, settings, preset)
    base = _clamp_shape(inherited, settings) if inherited is not None else rec
    updates = {}
    if "depth" not in sent:
        updates["depth"] = base.depth
    if "extra_topics" not in sent:
        updates["extra_topics"] = base.extra_topics
    for name in ("main_topics", "children"):
        updates[name] = (
            _complete_range(getattr(req.shape, name), getattr(base, name)) if name in sent else getattr(base, name)
        )
    return req.shape.model_copy(update=updates) if updates else req.shape


def _inherit[M: BaseModel](inherited: M, sent: M, was_sent: bool) -> M:
    """The inherited settings, overridden field by field by the ones the request actually sent."""
    if not was_sent:
        return inherited
    return inherited.model_copy(update={name: getattr(sent, name) for name in sent.model_fields_set})


def _with_preset(req: TopicTreeRequestV2, merged: TopicTreeRequestV2, preset: Preset) -> TopicTreeRequestV2:
    """Fill from the preset what neither the request nor the inherited generation set.

    A field the request sent counts as set even when empty: `"educational_context_uri": []` keeps the preset's
    value out. Labels merge, the request's own winning."""
    frame_sent = req.frame.model_fields_set if "frame" in req.model_fields_set else set()
    frame_updates: dict = {
        name: getattr(preset.frame, name)
        for name in Frame.URI_FIELDS
        if not getattr(merged.frame, name) and name not in frame_sent
    }
    frame_updates["labels"] = merge_labels(preset.frame.labels, merged.frame.labels)
    hints_sent = req.hints.model_fields_set if "hints" in req.model_fields_set else set()
    hint_updates = {}
    context = preset.hints.context
    if context and merged.hints.context is None and "context" not in hints_sent:
        hint_updates["context"] = context
    # The preset's order is not written into hints.order: that field is what the caller asked for (see preset_order).
    return merged.model_copy(
        update={
            "frame": merged.frame.model_copy(update=frame_updates),
            "hints": merged.hints.model_copy(update=hint_updates),
        }
    )


def _preset(name: str | None, settings: Settings | None) -> Preset | None:
    """The named preset; an unknown name was rejected for a sent preset, and an inherited one that is gone no longer
    matters (its values are in the recorded generation)."""
    return presets_in(settings.presets_dir if settings else None).get(name) if name else None


def _without_preset(generation: GenerationIn, req: TopicTreeRequestV2, settings: Settings | None) -> GenerationIn:
    """A refine that sends another preset (or null) drops what the old one put into the recorded generation, so the
    new one (or the neutral default) applies. Values the caller set on the base stay when they differ from the old
    preset's; a value equal to it cannot be told apart and goes too. An old preset that no longer exists leaves its
    values in place (only the shape is compared with the neutral default)."""
    old = _preset(generation.preset, settings)
    updates: dict = {}
    if old is not None and generation.frame is not None:
        cleared = {
            name: []
            for name in Frame.URI_FIELDS
            if getattr(old.frame, name) and getattr(generation.frame, name) == getattr(old.frame, name)
        }
        updates["frame"] = generation.frame.model_copy(update=cleared)
    if old is not None and generation.hints is not None and old.hints.context == generation.hints.context:
        updates["hints"] = generation.hints.model_copy(update={"context": None})
    if generation.shape is not None:
        # The base may have been built without the structure inputs this refine adds: compare with both.
        plain = req.model_copy(update={"use_case": UseCase.topic, "items": None, "folders": None})
        recorded = _clamp_shape(generation.shape, settings).model_dump()
        if any(recorded == recommended_shape(r, settings, old).model_dump() for r in (req, plain)):
            updates["shape"] = None
    return generation.model_copy(update=updates)


def preset_order(req: TopicTreeRequestV2, settings: Settings | None = None) -> str | None:
    """The preset's order principle, when the request (or the inherited generation) names none of its own.

    It stays out of `hints.order` so that the caller's order alone counts as a binding one: for a tree the service
    designs it binds, for documents, folders and contents it is only a recommendation (see the context block)."""
    if req.hints.order:
        return None
    preset = _preset(req.preset, settings)
    return preset.hints.order if preset is not None else None


def effective_request(req: TopicTreeRequestV2, settings: Settings | None = None) -> TopicTreeRequestV2:
    generation = req.current_tree.generation if req.current_tree else None
    sent = req.model_fields_set
    updates: dict = {}
    if generation is not None and "preset" in sent and req.preset != generation.preset:
        generation = _without_preset(generation, req, settings)
    if generation is not None:
        if "topic" not in sent and generation.topic:
            updates["topic"] = generation.topic
        if "preset" not in sent and generation.preset:
            updates["preset"] = generation.preset
        if generation.hints is not None:
            updates["hints"] = _inherit(generation.hints, req.hints, "hints" in sent)
        if generation.options is not None:
            options = _inherit(generation.options, req.options, "options" in sent)
            # `assign_only` describes one call, not the tree: inheriting it would silently drop the next feedback.
            sent_assign_only = "options" in sent and "assign_only" in req.options.model_fields_set
            updates["options"] = options.model_copy(
                update={"assign_only": sent_assign_only and req.options.assign_only}
            )
        if generation.frame is not None:
            # Labels sent alone rename values of the inherited frame; a frame with URIs replaces it but keeps its labels.
            kept = req.frame if req.frame.has_uris() else generation.frame
            updates["frame"] = kept.model_copy(
                update={"labels": merge_labels(generation.frame.labels, req.frame.labels)}
            )

    merged = req.model_copy(update=updates) if updates else req
    preset = _preset(merged.preset, settings)
    if preset is not None:
        merged = _with_preset(req, merged, preset)
    inherited_shape = generation.shape if generation is not None else None
    resolved_shape = _resolve_shape(req, merged, inherited_shape, settings, preset)
    if resolved_shape != merged.shape:
        merged = merged.model_copy(update={"shape": resolved_shape})
    return merged
