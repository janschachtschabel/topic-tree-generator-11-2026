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
      : STRUCTURE_USE_CASES.includes(state.task)
        || ["x-document", "x-folders", "x-structure-materials"].some((id) => $(id).checked);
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

  /** On a base, switching the context empties what still holds the previous context's values, as the service does
      (effective._without_preset: the whole shape only if all of it is the old one, hints.context, the stage list);
      the new context's values then show as placeholders. */
  function clearPrevious(state, $, previousId) {
    const previous = contextById(state, previousId);
    if (!previous || !state.currentTree) return;
    const text = (id) => String($(id).value ?? "");
    const shapeIds = Object.keys(SHAPE_FIELDS);
    const oldShape = previous.shape || null;
    if (oldShape && shapeIds.every((id) => text(id) === String(SHAPE_FIELDS[id](oldShape)))) {
      for (const id of shapeIds) $(id).value = "";
    }
    if (previous.hints?.context && text("f-hint-context") === previous.hints.context) $("f-hint-context").value = "";
    const uris = previous.frame?.educational_context_uri || [];
    const loaded = state.loadedFrame?.educational_context_uri || [];
    const shown = text("f-context") && loaded[0] === text("f-context") ? loaded : [text("f-context")].filter(Boolean);
    if (uris.length && JSON.stringify(shown) === JSON.stringify(uris)) {
      $("f-context").value = "";
      if (state.loadedFrame) state.loadedFrame.educational_context_uri = [];
    }
  }

  /** Bound to both `input` and `change` of #f-ctx-preset, before the form's own listeners (target before bubbling):
      a select fires `input` first, whose refresh() would already record the new context as shown. */
  function onContextPicked(state, $) {
    if ($("f-ctx-preset").value !== (state.ctxShown || "")) clearPrevious(state, $, state.ctxShown);
  }

  window.TopicTreeCtxHints = { apply, clearPrevious, onContextPicked, hasStructureInputs };
})();
