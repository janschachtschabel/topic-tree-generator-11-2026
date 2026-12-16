/* Value chips under the multi-select vocabulary fields (subjects, educational levels, audiences). */
(() => {
  "use strict";

  /** Draws `uris` as chips into `box`. An unchanged list keeps its elements: the form refreshes on every blur,
      and rebuilding between mousedown and click would swallow the click on a remove button. */
  function render(box, uris, { label, removeAria, onRemove }) {
    const names = uris.map(label);
    const signature = JSON.stringify([uris, names.map(removeAria)]);
    box.hidden = uris.length === 0;
    if (box.dataset.chips === signature) return;
    box.dataset.chips = signature;
    box.replaceChildren(...uris.map((uri, i) => {
      const chip = document.createElement("span");
      chip.className = "chip";
      chip.append(names[i]);
      const rm = document.createElement("button");
      rm.type = "button";
      rm.className = "chip-remove";
      rm.textContent = "×";
      rm.setAttribute("aria-label", removeAria(names[i]));
      rm.addEventListener("click", () => onRemove(uri));
      chip.appendChild(rm);
      return chip;
    }));
  }

  /** Calls `add(value)` once a value of the add-select `select` is really chosen, then empties the select. A mouse
      pick from the open list commits on `change`. Keyboard browsing of a closed select also fires `change` (Chrome and
      Edge on Windows), so after a key the value commits only on Enter or when the field is left. */
  function bindAdder(select, add) {
    let browsing = false;
    const commit = () => {
      browsing = false;
      const value = select.value;
      if (!value) return;
      select.value = "";
      add(value);
    };
    select.addEventListener("pointerdown", () => { browsing = false; });
    select.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        if (e.preventDefault) e.preventDefault();
        commit();
      } else if (e.key !== "Tab") {
        browsing = true;
      }
    });
    select.addEventListener("change", () => { if (!browsing) commit(); });
    select.addEventListener("blur", () => { if (browsing) commit(); });
  }

  window.TopicTreeChips = { render, bindAdder };
})();
