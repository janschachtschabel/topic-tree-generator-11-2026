/* Shows what the chosen deployment context (`preset`) fills in: its values as placeholders of the empty form fields
   and as a one-line summary under the select. Placeholders only: the request still sends the preset, not the values. */
(() => {
  "use strict";

  const SHAPE_FIELDS = {
    "f-depth": (s) => s.depth,
    "f-main-min": (s) => s.main_topics?.min,
    "f-main-max": (s) => s.main_topics?.max,
    "f-child-min": (s) => s.children?.min,
    "f-child-max": (s) => s.children?.max,
  };
  const HINT_FIELDS = { "f-hint-context": "context", "f-hint-order": "order" };
  // Mirrors effective.recommended_shape: inputs with their own structure keep it, the preset's shape is not used.
  const STRUCTURE_TASKS = ["document", "folders", "contents", "assign"];
  const STRUCTURE_BOXES = ["x-document", "x-folders", "x-structure-materials"];

  function setPlaceholder(field, value, t) {
    field.dataset.basePlaceholder ??= field.placeholder;
    const base = field.dataset.i18nPlaceholder ? t(field.dataset.i18nPlaceholder) : field.dataset.basePlaceholder;
    field.placeholder = value === undefined || value === null || value === "" ? base : String(value);
  }

  function summary(ctx, shape, stage, t) {
    const parts = [];
    if (ctx.shape && !Object.keys(shape).length) parts.push(t("ctx.shapeFromInput"));
    if (shape.depth) parts.push(t("ctx.depth", { n: shape.depth }));
    if (shape.main_topics) parts.push(t("ctx.main", { min: shape.main_topics.min, max: shape.main_topics.max }));
    if (shape.children) parts.push(t("ctx.children", { min: shape.children.min, max: shape.children.max }));
    if (stage) parts.push(t("ctx.stage", { label: stage }));
    if (ctx.hints?.order) parts.push(t("ctx.order", { text: ctx.hints.order }));
    if (ctx.hints?.context) parts.push(t("ctx.context"));
    return parts.length ? t("ctx.summary", { parts: parts.join(" · ") }) : "";
  }

  /** Shows the context picked in #f-ctx-preset; `$` returns an element by id, `t` translates. */
  function apply(state, $, t) {
    const ctx = (state.contexts || []).find((c) => c.id === $("f-ctx-preset").value) || null;
    const structured = STRUCTURE_TASKS.includes(state.task) || STRUCTURE_BOXES.some((id) => $(id).checked);
    const shape = (!structured && ctx?.shape) || {};
    for (const [id, pick] of Object.entries(SHAPE_FIELDS)) setPlaceholder($(id), pick(shape), t);
    for (const [id, key] of Object.entries(HINT_FIELDS)) setPlaceholder($(id), ctx?.hints?.[key], t);
    const uri = (ctx?.frame?.educational_context_uri || [])[0];
    const stage = uri ? (state.vocabIndex || {})[uri] || uri : "";
    const any = $("f-context").options[0];
    if (any) any.textContent = stage ? t("select.fromCtx", { label: stage }) : t(any.dataset.i18n || "select.any");
    const line = ctx ? summary(ctx, shape, stage, t) : "";
    $("ctx-preset-summary").textContent = line;
    $("ctx-preset-summary").hidden = !line;
  }

  window.TopicTreeCtxHints = { apply };
})();
