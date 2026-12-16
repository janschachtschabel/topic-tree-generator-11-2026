// Value chips under the multi-select vocabulary fields (chips.js), with the fake DOM.
const test = require("node:test");
const assert = require("node:assert/strict");
const { load } = require("./fakedom.cjs");

function setup() {
  const { W, document } = load(["chips.js"]);
  const box = document.createElement("div");
  const removed = [];
  const render = (uris, aria = (name) => `remove ${name}`) =>
    W.TopicTreeChips.render(box, uris, { label: (u) => u.toUpperCase(), removeAria: aria, onRemove: (u) => removed.push(u) });
  return { box, removed, render };
}

test("each value is a chip with a labelled remove button; no values hide the list", () => {
  const { box, removed, render } = setup();
  render(["a", "b"]);
  assert.equal(box.hidden, false);
  const buttons = box.querySelectorAll("button.chip-remove");
  assert.deepEqual(buttons.map((b) => b.getAttribute("aria-label")), ["remove A", "remove B"]);
  buttons[1].dispatch("click");
  assert.deepEqual(removed, ["b"]);
  render([]);
  assert.equal(box.hidden, true);
});

test("an unchanged list keeps its chips, so a click that blurs a text field still reaches the button", () => {
  // Regression 16.12.2026: blurring a text field refreshed the form, the chips were rebuilt between
  // mousedown and click, and the first × click after typing did nothing.
  const { box, render } = setup();
  render(["a", "b"]);
  const before = box.querySelectorAll("button.chip-remove")[0];
  render(["a", "b"]);
  assert.equal(box.querySelectorAll("button.chip-remove")[0], before);
  render(["a"]);
  assert.notEqual(box.querySelectorAll("button.chip-remove")[0], before);
  const kept = box.querySelectorAll("button.chip-remove")[0];
  render(["a"], (name) => `entfernen ${name}`);
  assert.equal(box.querySelectorAll("button.chip-remove")[0].getAttribute("aria-label"), "entfernen A", "language switch redraws");
  assert.notEqual(box.querySelectorAll("button.chip-remove")[0], kept);
});

function adder() {
  const { W, document } = load(["chips.js"]);
  const select = document.createElement("select");
  const added = [];
  W.TopicTreeChips.bindAdder(select, (uri) => added.push(uri));
  const fire = (type, extra = {}) => { for (const fn of select.listeners[type] || []) fn({ target: select, ...extra }); };
  return { select, added, fire };
}

test("a mouse pick from the open list adds the value and empties the select", () => {
  const { select, added, fire } = adder();
  fire("pointerdown");
  select.value = "sek1";
  fire("change");
  assert.deepEqual(added, ["sek1"]);
  assert.equal(select.value, "");
});

test("arrowing through a closed select adds nothing until Enter or leaving the field", () => {
  // Review 16.12.2026: Chrome/Edge on Windows fire change on every arrow press of a closed select; resetting it
  // there sent keyboard users back to the top, so only the first option could ever be added.
  const { select, added, fire } = adder();
  for (const value of ["kita", "grundschule", "sek1"]) {
    fire("keydown", { key: "ArrowDown" });
    select.value = value;
    fire("change");
  }
  assert.deepEqual(added, []);
  assert.equal(select.value, "sek1", "the highlighted value stays for the next arrow press");
  fire("keydown", { key: "Enter" });
  assert.deepEqual(added, ["sek1"]);
  assert.equal(select.value, "");
  fire("keydown", { key: "ArrowDown" });
  select.value = "sek2";
  fire("change");
  fire("blur");
  assert.deepEqual(added, ["sek1", "sek2"]);
  assert.equal(select.value, "");
});
