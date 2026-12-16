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
  el("f-context").options = [{ value: "", textContent: "any", dataset: { i18n: "select.addContext" } }];
  const ctx = { window: {}, console };
  vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(path.join(STATIC, "ctxhints.js"), "utf8"), ctx);
  const t = (key, vars) => `${key}${vars ? JSON.stringify(vars) : ""}`;
  const state = { task: "topic", contexts: [SCHULE, HOCHSCHULE], contextUris: [], vocabIndex: { [SCHULE.frame.educational_context_uri[0]]: "Schule" } };
  const show = (id, payload = { mode: "create", use_case: "topic" }) => {
    el("f-ctx-preset").value = id;
    ctx.window.TopicTreeCtxHints.apply(state, el, t, payload);
  };
  show.state = state;
  return { els, el, show, ctxHints: () => ctx.window.TopicTreeCtxHints };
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
  assert.equal(el("f-context").options[0].textContent, "select.addContext");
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
  // Server rule (effective.has_structure_inputs), decided from the request being built.
  const doc = { mode: "create", use_case: "topic", items: [{ title: "Lehrplan", use: ["structure"] }] };
  for (const payload of [
    { mode: "create", use_case: "document" }, { mode: "create", use_case: "folders" }, { mode: "create", use_case: "contents" },
    doc, { mode: "create", use_case: "topic", folders: [{ title: "A" }] },
    { mode: "create", use_case: "topic", folders: [{ title: "A" }], folders_use: ["structure"] },
  ]) {
    const { el, show } = load();
    show("schule", payload);
    assert.equal(el("f-depth").placeholder, "base-f-depth", JSON.stringify(payload));
    assert.equal(el("f-context").options[0].textContent, 'select.fromCtx{"label":"Schule"}', "the frame still applies");
    assert.match(el("ctx-preset-summary").textContent, /ctx\.shapeFromInput/);
    assert.doesNotMatch(el("ctx-preset-summary").textContent, /ctx\.depth/);
  }
  for (const payload of [
    { mode: "create", use_case: "topic", folders: [{ title: "A" }], folders_use: ["content"] },
    { mode: "create", use_case: "topic", items: [{ title: "Video" }] },
    { mode: "refine", use_case: null, folders: [{ title: "A" }] },
  ]) {
    const { el, show } = load();
    show("schule", payload);
    assert.equal(el("f-depth").placeholder, "3", JSON.stringify(payload));
  }
});

test("the summary leaves out what the form already sets", () => {
  const { el, show } = load();
  el("f-depth").value = "2";
  show.state.contextUris.push("http://w3id.org/openeduhub/vocabs/educationalContext/hochschule");
  show("schule");
  const line = el("ctx-preset-summary").textContent;
  assert.doesNotMatch(line, /ctx\.depth/);
  assert.doesNotMatch(line, /ctx\.stage/);
  assert.match(line, /ctx\.main/);
  assert.equal(el("f-context").options[0].textContent, "select.addContext", "own stages replace the context's");
});

test("switching the context on a base empties what the service drops: a whole old shape, the old stage", () => {
  // Review 15.12.2026: the service drops the old preset's values (effective._without_preset); the form kept them.
  const { el, show, ctxHints } = load();
  show.state.currentTree = { collection: [] };
  show.state.contextUris.push(SCHULE.frame.educational_context_uri[0]);
  Object.assign(el("f-depth"), { value: "3" });
  for (const [id, v] of [["f-main-min", "5"], ["f-main-max", "15"], ["f-child-min", "3"], ["f-child-max", "8"]]) {
    el(id).value = v;
  }
  ctxHints().clearPrevious(show.state, el, "schule");
  for (const id of ["f-depth", "f-main-min", "f-main-max", "f-child-min", "f-child-max"]) {
    assert.equal(el(id).value, "", id);
  }
  assert.deepEqual([...show.state.contextUris], []);
});

test("switching the context on a base keeps stages chosen by hand, as the service keeps them", () => {
  const { show, ctxHints, el } = load();
  show.state.currentTree = { collection: [] };
  const sek1 = "http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1";
  show.state.contextUris.push(SCHULE.frame.educational_context_uri[0], sek1);
  ctxHints().clearPrevious(show.state, el, "schule");
  assert.deepEqual([...show.state.contextUris], [SCHULE.frame.educational_context_uri[0], sek1]);
});

test("a shape changed by hand on a base is kept whole, as the service keeps it", () => {
  const { el, show, ctxHints } = load();
  show.state.currentTree = { collection: [] };
  for (const [id, v] of [["f-depth", "2"], ["f-main-min", "5"], ["f-main-max", "15"], ["f-child-min", "3"], ["f-child-max", "8"]]) {
    el(id).value = v;
  }
  ctxHints().clearPrevious(show.state, el, "schule");
  assert.equal(el("f-depth").value, "2");
  assert.equal(el("f-main-max").value, "15");
});

test("picking a context clears against the one shown before, even after the select's input event refreshed", () => {
  // Review 15.12.2026: a select fires input before change; the input refresh already recorded the new context.
  const { el, show, ctxHints } = load();
  show.state.currentTree = { collection: [] };
  show("hochschule");
  el("f-hint-context").value = "Hochschullehre und Studium";
  el("f-ctx-preset").value = "schule";
  ctxHints().onContextPicked(show.state, el); // input event, before the form's refresh
  assert.equal(el("f-hint-context").value, "");
  el("f-hint-context").value = "eigener Text";
  show("schule"); // the form's refresh
  ctxHints().onContextPicked(show.state, el); // change event: nothing left to do
  assert.equal(el("f-hint-context").value, "eigener Text");
});

test("without a base, switching the context leaves the fields alone", () => {
  const { el, show, ctxHints } = load();
  el("f-depth").value = "3";
  ctxHints().clearPrevious(show.state, el, "schule");
  assert.equal(el("f-depth").value, "3");
});
