/* Pure line parsers of the test UI: material lines, folder outlines, tree node lists and change-editor rows. No DOM. */
(() => {
  "use strict";

  const TITLE = "cm:title";
  const KEYWORDS = "cclom:general_keyword";
  const DESCRIPTION = "cm:description";
  const INDENT = 2;

  function lines(text) {
    return String(text || "").replace(/\r\n?/g, "\n").split("\n");
  }

  function first(item, prop) {
    const values = (item && item.properties && item.properties[prop]) || [];
    return values.length ? String(values[0]) : "";
  }

  /** `Titel | kw1, kw2 | Beschreibung` per line; blank lines are skipped, a missing title is an error. */
  function parseMaterialLines(text, idPrefix, use) {
    const items = [];
    const errors = [];
    lines(text).forEach((raw, index) => {
      if (!raw.trim()) return;
      const [title = "", keywords = "", ...rest] = raw.split("|").map((part) => part.trim());
      if (!title) {
        errors.push({ line: index + 1, key: "err.materialTitle" });
        return;
      }
      const properties = { [TITLE]: [title] };
      const kws = keywords.split(",").map((k) => k.trim()).filter(Boolean);
      if (kws.length) properties[KEYWORDS] = kws;
      const description = rest.join(" | ").trim();
      if (description) properties[DESCRIPTION] = [description];
      items.push({ id: `${idPrefix}${items.length + 1}`, use: [...use], properties });
    });
    return { items, errors };
  }

  /** Inverse of parseMaterialLines; `null` when an item carries data the line format cannot hold. */
  function materialLinesFromItems(items) {
    const out = [];
    for (const item of items || []) {
      const title = first(item, TITLE);
      if (!title || item.nodeId || item.fulltext || item.path) return null;
      const extra = Object.keys(item.properties || {}).filter((k) => ![TITLE, KEYWORDS, DESCRIPTION].includes(k));
      if (extra.length) return null;
      const keywords = ((item.properties || {})[KEYWORDS] || []).join(", ");
      const description = first(item, DESCRIPTION);
      const parts = [title];
      if (keywords || description) parts.push(keywords);
      if (description) parts.push(description);
      out.push(parts.join(" | "));
    }
    return out.join("\n");
  }

  /** Indented outline: one folder per line, 2 spaces (or a tab) per level, `- Titel` is a file of the folder above. */
  function parseFolderOutline(text) {
    const folders = [];
    const items = [];
    const errors = [];
    const stack = [];
    lines(text).forEach((raw, index) => {
      if (!raw.trim()) return;
      const expanded = raw.replace(/\t/g, " ".repeat(INDENT));
      const spaces = expanded.length - expanded.trimStart().length;
      const content = expanded.trim();
      const isFile = /^-\s*/.test(content);
      const level = spaces / INDENT;
      const fail = (key) => errors.push({ line: index + 1, key });
      if (spaces % INDENT !== 0) return fail("err.folderIndent");
      if (isFile) {
        if (!stack.length) return fail("err.fileWithoutFolder");
        if (level < 1 || level > stack.length) return fail("err.folderIndent");
        const title = content.replace(/^-\s*/, "").trim();
        if (!title) return fail("err.materialTitle");
        const id = `f${items.length + 1}`;
        items.push({ id, use: ["content"], properties: { [TITLE]: [title] } });
        stack[level - 1].items.push(id);
        return undefined;
      }
      if (level > stack.length) return fail("err.folderIndent");
      stack.length = level;
      const folder = { title: content, items: [], subcollections: [] };
      (level ? stack[level - 1].subcollections : folders).push(folder);
      stack.push(folder);
      return undefined;
    });
    return { folders, items, errors };
  }

  /** Inverse of parseFolderOutline for presets: item ids are replaced by the items' titles. */
  function folderOutlineFromPayload(folders, items) {
    const titles = new Map((items || []).map((item) => [item.id, first(item, TITLE) || item.id]));
    const out = [];
    function visit(list, depth) {
      for (const folder of list || []) {
        const pad = " ".repeat(depth * INDENT);
        out.push(`${pad}${folder.title}`);
        for (const id of folder.items || []) out.push(`${pad}${" ".repeat(INDENT)}- ${titles.get(id) || id}`);
        visit(folder.subcollections, depth + 1);
      }
    }
    visit(folders, 0);
    return out.join("\n");
  }

  /** Pre-order list of tree nodes for key pickers. */
  function treeNodeOptions(collection) {
    const out = [];
    function visit(list, depth) {
      for (const node of list || []) {
        if (node.key) out.push({ key: node.key, title: node.title, depth });
        visit(node.subcollections, depth + 1);
      }
    }
    visit(collection, 1);
    return out;
  }

  /** Nodes without a service key: the change editor and the tree actions cannot address them yet. */
  function countKeyless(collection) {
    return (collection || []).reduce((n, node) => n + (node.key ? 0 : 1) + countKeyless(node.subcollections), 0);
  }

  /** Option text of a preset; inside the "Kombinationen" group the "Kombination:" prefix only repeats the group. */
  function presetOptionLabel(title, inComboGroup) {
    return inComboGroup ? String(title).replace(/^Kombination:\s*/, "") : String(title);
  }

  /** All nodes of a collection, with or without a service key (a tree from the repository has none). */
  function countNodes(collection) {
    return (collection || []).reduce((n, node) => n + 1 + countNodes(node.subcollections), 0);
  }

  const text = (value) => String(value ?? "").trim();

  const REQUIRED = {
    add: ["title"],
    remove: ["key"],
    rename: ["key", "title"],
    edit: ["key", "description"],
    move: ["key"],
    merge: ["keys", "title"],
    split: ["key", "hint"],
    describe: ["key"],
  };

  function changeFromRow(row) {
    const out = { op: row.op };
    if (row.op === "add") {
      out.title = text(row.title);
      if (text(row.parent)) out.parent = text(row.parent);
    } else if (row.op === "merge") {
      out.keys = [...row.keys];
      out.title = text(row.title);
    } else {
      out.key = text(row.key);
      if (row.op === "rename") out.title = text(row.title);
      if (row.op === "edit") out.properties = { ...(row.otherProps || {}), "cm:description": [text(row.description)] };
      if (row.op === "move") out.to = text(row.to) || null;
      if (row.op === "split") out.hint = text(row.hint);
      if (row.op === "describe" && text(row.basis)) out.hint = text(row.basis);
    }
    return out;
  }

  /** Change-editor rows -> `feedback.changes`; errors name the 1-based row and the missing field. */
  function validateChanges(rows) {
    const changes = [];
    const errors = [];
    (rows || []).forEach((row, index) => {
      const required = REQUIRED[row.op];
      if (!required) {
        errors.push({ row: index + 1, field: "op" });
        return;
      }
      const missing = required.filter((field) =>
        field === "keys" ? (row.keys || []).filter(Boolean).length < 2 : !text(row[field]),
      );
      for (const field of missing) errors.push({ row: index + 1, field });
      if (!missing.length) changes.push(changeFromRow({ ...row, keys: (row.keys || []).filter(Boolean) }));
    });
    return { changes, errors };
  }

  const api = {
    parseMaterialLines, materialLinesFromItems, parseFolderOutline, folderOutlineFromPayload, treeNodeOptions, countNodes,
    countKeyless, presetOptionLabel, validateChanges,
  };
  if (typeof module === "object" && module.exports) module.exports = api;
  if (typeof window === "object") window.TopicTreeParsers = api;
})();
