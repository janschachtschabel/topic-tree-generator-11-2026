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

  window.TopicTreeChips = { render };
})();
