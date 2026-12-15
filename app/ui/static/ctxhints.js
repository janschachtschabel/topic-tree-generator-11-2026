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
  const STRUCTURE_USE_CASES = ["document", "folders", "contents"];

  /** Mirrors effective.has_structure_inputs: such requests keep their own structure, the preset's shape is unused. */
  function hasStructureInputs(payload) {
    if (STRUCTURE_USE_CASES.includes(payload.use_case)) return true;
    const foldersUse = payload.folders_use || ["structure", "content"];
    if ((payload.folders || []).length && payload.mode === "create" && foldersUse.includes("structure")) return true;
    const ownUse = (item) => item.use || (payload.use_case === "contents" ? ["structure", "content"] : ["content"]);
    return (payload.items || []).some((item) => ownUse(item).includes("structure"));
  }

  function setPlaceholder(field, value, t) {
    field.dataset.basePlaceholder ??= field.placeholder;
    const base = field.dataset.i18nPlaceholder ? t(field.dataset.i18nPlaceholder) : field.dataset.basePlaceholder;
    field.placeholder = value === undefined || value === null || value === "" ? base : String(value);
  }

  const filled = ($, id) => String($(id).value ?? "").trim() !== "";

  /** Summary of what still comes from the context, leaving out what the form already sets. */
  function summary(ctx, shape, stage, $, t) {
    const parts = [];
    if (ctx.shape && !Object.keys(shape).length) parts.push(t("ctx.shapeFromInput"));
    if (shape.depth && !filled($, "f-depth")) parts.push(t("ctx.depth", { n: shape.depth }));
    if (shape.main_topics && !filled($, "f-main-min") && !filled($, "f-main-max")) {
      parts.push(t("ctx.main", { min: shape.main_topics.min, max: shape.main_topics.max }));
    }
    if (shape.children && !filled($, "f-child-min") && !filled($, "f-child-max")) {
      parts.push(t("ctx.children", { min: shape.children.min, max: shape.children.max }));
    }
    if (stage && !filled($, "f-context")) parts.push(t("ctx.stage", { label: stage }));
    if (ctx.hints?.order && !filled($, "f-hint-order")) parts.push(t("ctx.order", { text: ctx.hints.order }));
    if (ctx.hints?.context && !filled($, "f-hint-context")) parts.push(t("ctx.context"));
    return parts.length ? t("ctx.summary", { parts: parts.join(" · ") }) : "";
  }

  const contextById = (state, id) => (state.contexts || []).find((c) => c.id === id) || null;

  /** Shows the context picked in #f-ctx-preset. `$` returns an element by id, `t` translates, `payload` is the
      request being built (null while the form is invalid: then the visible task decides about structure inputs). */
  function apply(state, $, t, payload) {
    const ctx = contextById(state, $("f-ctx-preset").value);
    state.ctxShown = ctx ? ctx.id : "";
    const structured = payload
      ? hasStructureInputs(payload)
      : STRUCTURE_USE_CASES.includes(state.task) || ["x-document", "x-folders"].some((id) => $(id).checked);
    const shape = (!structured && ctx?.shape) || {};
    for (const [id, pick] of Object.entries(SHAPE_FIELDS)) setPlaceholder($(id), pick(shape), t);
    for (const [id, key] of Object.entries(HINT_FIELDS)) setPlaceholder($(id), ctx?.hints?.[key], t);
    const uri = (ctx?.frame?.educational_context_uri || [])[0];
    const stage = uri ? (state.vocabIndex || {})[uri] || uri : "";
    const any = $("f-context").options[0];
    if (any) any.textContent = stage ? t("select.fromCtx", { label: stage }) : t(any.dataset.i18n || "select.any");
    const line = ctx ? summary(ctx, shape, stage, $, t) : "";
    // Rewritten only on change: the line is a live region and refresh() runs on every keystroke.
    if ($("ctx-preset-summary").textContent !== line) $("ctx-preset-summary").textContent = line;
    $("ctx-preset-summary").hidden = !line;
  }

  /** On a base, switching the context empties the fields still holding the previous context's values, as the service
      does (effective._without_preset); the new context's values then show as placeholders. */
  function clearPrevious(state, $, previousId) {
    const previous = contextById(state, previousId);
    if (!previous || !state.currentTree) return;
    const same = (id, value) => value !== undefined && value !== null && String($(id).value) === String(value);
    for (const [id, pick] of Object.entries(SHAPE_FIELDS)) if (same(id, pick(previous.shape || {}))) $(id).value = "";
    for (const [id, key] of Object.entries(HINT_FIELDS)) if (same(id, previous.hints?.[key])) $(id).value = "";
    const uris = previous.frame?.educational_context_uri || [];
    if (uris.length && same("f-context", uris[0])) {
      $("f-context").value = "";
      if (state.loadedFrame) state.loadedFrame.educational_context_uri = [];
    }
  }

  window.TopicTreeCtxHints = { apply, clearPrevious, hasStructureInputs };
})();
