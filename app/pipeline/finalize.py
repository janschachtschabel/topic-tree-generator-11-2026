"""Turn the working tree into the v2 answer: node properties from the frame, version chain, generation record."""

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.domain.tree import Node
from app.schemas.common import ItemUse, NodeStatus
from app.schemas.properties import Properties
from app.schemas.request_v2 import FeedbackEntry, Frame, TopicTreeRequestV2
from app.schemas.response_v2 import (
    ChangeRecord,
    Generation,
    InputCounts,
    ItemCounts,
    Metadata,
    NodeOut,
    Question,
    ServiceWarning,
    StructureInfo,
    TopicTreeResponseV2,
    Unassigned,
    Usage,
)
from app.version import service_version
from app.vocab.labels import caller_label, label, resolve_labels

_VERSION = re.compile(r"^v(\d+)$")
_TEACHER = "http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher"
_AUDIENCE = {_TEACHER: "Lehrkräfte", "http://w3id.org/openeduhub/vocabs/intendedEndUserRole/learner": "Lernende"}


@dataclass
class FinalizeInput:
    roots: list[Node]
    title: str
    description: str = ""
    structure: StructureInfo | None = None
    unassigned: list[Unassigned] = field(default_factory=list)
    changes: list[ChangeRecord] = field(default_factory=list)
    questions: list[Question] = field(default_factory=list)
    warnings: list[ServiceWarning] = field(default_factory=list)


def next_version(current: str | None) -> tuple[str, str | None]:
    """(new version, based_on). Unknown version strings count as v1."""
    if current is None:
        return "v1", None
    match = _VERSION.match(current)
    return f"v{int(match.group(1)) + 1 if match else 2}", current


def node_properties(node: Node, frame: Frame) -> Properties:
    props = Properties.model_validate(node.properties.dump_v2())
    props.set("cm:title", [node.title])
    props.set("ccm:collectionshorttitle", [node.shorttitle or node.title])
    if node.description:
        props.set("cm:description", [node.description])
    if node.keywords:
        props.set("cclom:general_keyword", node.keywords)
    else:
        props.root.pop("cclom:general_keyword", None)
    # Frame values apply to every node unless the node is already scoped more narrowly.
    for key, values in (
        ("ccm:taxonid", frame.discipline_uri),
        ("ccm:educationalcontext", frame.educational_context_uri),
        ("ccm:educationalintendedenduserrole", frame.intended_end_user_role_uri),
    ):
        if values and not props.values(key):
            props.set(key, values)
    return props


def to_node_out(node: Node, frame: Frame, *, keep_properties: bool = False) -> NodeOut:
    """`keep_properties` (assign_only): the caller's properties come back exactly as sent."""
    properties = Properties.model_validate(node.properties.dump_v2()) if keep_properties else None
    return NodeOut(
        key=node.key,
        nodeId=node.node_id,
        title=node.title,
        shorttitle=node.shorttitle or node.title,
        status=node.status or NodeStatus.new,
        origin=node.origin,
        confidence=node.confidence,
        properties=properties if properties is not None else node_properties(node, frame),
        contents=node.contents,
        subcollections=[to_node_out(child, frame, keep_properties=keep_properties) for child in node.children],
    )


def _input_counts(req: TopicTreeRequestV2) -> InputCounts:
    items = req.items or []
    uses = [req.effective_use(item) for item in items]
    return InputCounts(
        folders=len(req.folders or []),
        items=ItemCounts(
            structure=sum(ItemUse.structure in u for u in uses), content=sum(ItemUse.content in u for u in uses)
        ),
    )


def _feedback_history(req: TopicTreeRequestV2, version: str) -> list[FeedbackEntry]:
    history = list(req.current_tree.generation.feedback) if req.current_tree and req.current_tree.generation else []
    if req.feedback and (req.feedback.text or req.feedback.changes) and not req.options.assign_only:
        text = req.feedback.text or f"{len(req.feedback.changes)} strukturierte Änderungen"
        history.append(FeedbackEntry(version=version, text=text))
    return history


def _audience(frame: Frame) -> str:
    """The audience in words; empty when the frame names none (no default audience)."""
    roles = frame.intended_end_user_role_uri
    names = (caller_label(r, frame.labels) or _AUDIENCE.get(r) or label(r) or _tail(r) for r in roles)
    return ", ".join(dict.fromkeys(names))


def _tail(uri: str) -> str:
    return uri.rstrip("/").rsplit("/", 1)[-1]


def _collect_vocab_uris(frame: Frame, nodes: list[NodeOut]) -> list[str]:
    uris: list[str] = [
        *frame.discipline_uri,
        *frame.educational_context_uri,
        *frame.intended_end_user_role_uri,
    ]

    def visit(items: list[NodeOut]) -> None:
        for node in items:
            for key in ("ccm:taxonid", "ccm:educationalcontext", "ccm:educationalintendedenduserrole"):
                uris.extend(node.properties.values(key))
            visit(node.subcollections)

    visit(nodes)
    return uris


def _recorded_frame(req: TopicTreeRequestV2) -> Frame:
    """assign_only leaves the nodes as they were, so the tree keeps the frame it was made with."""
    generation = req.current_tree.generation if req.current_tree else None
    if req.options.assign_only and generation is not None and generation.frame is not None:
        return generation.frame
    return req.frame


def finalize(
    req: TopicTreeRequestV2, data: FinalizeInput, *, model: str | None, usage: dict[str, Any], duration_ms: int
) -> TopicTreeResponseV2:
    # A tree without version (hand-built or legacy) counts as v1, so its refine still gets a version chain.
    current = (req.current_tree.version or "v1") if req.current_tree else None
    version, based_on = next_version(current)
    keep = req.options.assign_only
    frame = _recorded_frame(req)
    collection = [to_node_out(node, req.frame, keep_properties=keep) for node in data.roots]
    generation = Generation(
        mode=req.mode,
        use_case=req.use_case,
        topic=req.topic,
        preset=req.preset,
        frame=frame,
        shape=req.shape,
        hints=req.hints,
        options=req.options,
        inputs=_input_counts(req),
        feedback=_feedback_history(req, version),
        structure=data.structure,
        usage=Usage(**{**usage, "duration_ms": duration_ms}),
        generator_version=service_version(),
        model=model,
    )
    metadata = Metadata(
        title=data.title,
        description=data.description,
        target_audience=_audience(frame),
        created_at=datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        version=version,
        based_on=based_on,
        vocab_labels=resolve_labels(_collect_vocab_uris(frame, collection), frame.labels),
        generation=generation,
    )
    return TopicTreeResponseV2(
        metadata=metadata,
        collection=collection,
        unassigned=data.unassigned,
        changes=data.changes,
        questions=data.questions,
        warnings=data.warnings,
    )
