// What a chosen deployment context fills in is shown as placeholders of the empty form fields (ctxhints.js).
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const STATIC = path.join(__dirname, "..", "..", "app", "ui", "static");
const SCHULE = {
  id: "schule", name: "Schule",
  frame: { educational_context_uri: ["http://w3id.org/openeduhub/vocabs/educationalContext/schule"] },
  hints: {},
  shape: { depth: 3, main_topics: { min: 5, max: 15 }, children: { min: 3, max: 8 } },
};
const HOCHSCHULE = {
  id: "hochschule", name: "Hochschule", frame: {}, shape: null,
  hints: { context: "Hochschullehre und Studium", order: "Teilgebiete des Fachs" },
};

function load() {
  const els = {};
  const el = (id) => (els[id] ||= { id, value: "", placeholder: `base-${id}`, dataset: {}, textContent: "", hidden: false, options: [] });
  for (const id of ["f-hint-context", "f-hint-order"]) el(id).dataset.i18nPlaceholder = `ph.${id}`;
  el("f-context").options = [{ value: "", textContent: "any", dataset: { i18n: "select.any" } }];
  const ctx = { window: {}, console };
  vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(path.join(STATIC, "ctxhints.js"), "utf8"), ctx);
  const t = (key, vars) => `${key}${vars ? JSON.stringify(vars) : ""}`;
  const state = { task: "topic", contexts: [SCHULE, HOCHSCHULE], vocabIndex: { [SCHULE.frame.educational_context_uri[0]]: "Schule" } };
  const show = (id) => { el("f-ctx-preset").value = id; ctx.window.TopicTreeCtxHints.apply(state, el, t); };
  show.state = state;
  return { els, el, show };
}

test("a context's shape, stage and hints appear as placeholders and in a summary", () => {
  const { el, show } = load();
  show("schule");
  assert.equal(el("f-depth").placeholder, "3");
  assert.equal(el("f-main-min").placeholder, "5");
  assert.equal(el("f-main-max").placeholder, "15");
  assert.equal(el("f-child-min").placeholder, "3");
  assert.equal(el("f-child-max").placeholder, "8");
  assert.equal(el("f-context").options[0].textContent, 'select.fromCtx{"label":"Schule"}');
  assert.match(el("ctx-preset-summary").textContent, /^ctx\.summary.*ctx\.depth.*ctx\.main.*ctx\.children.*ctx\.stage/);
  assert.equal(el("ctx-preset-summary").hidden, false);
  show("hochschule");
  assert.equal(el("f-hint-context").placeholder, "Hochschullehre und Studium");
  assert.equal(el("f-hint-order").placeholder, "Teilgebiete des Fachs");
  assert.equal(el("f-depth").placeholder, "base-f-depth", "a context without shape restores the default");
  assert.equal(el("f-context").options[0].textContent, "select.any");
});

test("no context restores every default placeholder and hides the summary", () => {
  const { el, show } = load();
  show("schule");
  show("");
  for (const id of ["f-depth", "f-main-min", "f-main-max", "f-child-min", "f-child-max"]) {
    assert.equal(el(id).placeholder, `base-${id}`, id);
  }
  assert.equal(el("f-hint-context").placeholder, "ph.f-hint-context", "i18n placeholders follow the language");
  assert.equal(el("ctx-preset-summary").hidden, true);
});

test("an unknown context id (e.g. from an old base) changes nothing", () => {
  const { el, show } = load();
  show("gibt-es-nicht");
  assert.equal(el("f-depth").placeholder, "base-f-depth");
});

test("inputs with their own structure keep their shape, so the context's shape is not offered there", () => {
  // Server rule (effective.recommended_shape): documents, folders and structure materials bring their own structure.
  for (const [task, box] of [["document", null], ["folders", null], ["contents", null], ["topic", "x-document"],
    ["topic", "x-folders"], ["topic", "x-structure-materials"]]) {
    const { el, show } = load();
    el("x-document").checked = el("x-folders").checked = el("x-structure-materials").checked = false;
    if (box) el(box).checked = true;
    show.state.task = task;
    show("schule");
    assert.equal(el("f-depth").placeholder, "base-f-depth", `${task} ${box}`);
    assert.equal(el("f-context").options[0].textContent, 'select.fromCtx{"label":"Schule"}', "the frame still applies");
    assert.match(el("ctx-preset-summary").textContent, /ctx\.shapeFromInput/);
    assert.doesNotMatch(el("ctx-preset-summary").textContent, /ctx\.depth/);
  }
});
