// Builds page content and changes what is on the screen into it, touching only the differences.
// Every part of the page is a function "state -> elements"; `patch` keeps the elements that are already there,
// so pictures do not reload, fields keep their text and nothing blinks.

import {BRANDS} from "./brands.js";

// All page content goes through text nodes: names and notes come from the web.
// `key` names an element that must stay itself when its neighbours change, such as one game's card.
export const el = (tag, props = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) /^(aria-|role$)/.test(k) ? e.setAttribute(k, v) : (e[k] = v);
  e.props = props;
  e.append(...clean(kids));
  return e;
};
const clean = kids => kids.flat(9).filter(x => x != null && x !== false && x !== "");

function sync(old, now) {
  if (old.nodeType !== Node.ELEMENT_NODE) { if (old.data !== now.data) old.data = now.data; return; }
  const was = old.props || {}, want = now.props || {}, choice = old.nodeName === "SELECT" && now.value;
  for (const a of [...old.attributes]) if (a.name !== "disabled" && !now.hasAttribute(a.name)) old.removeAttribute(a.name);
  for (const a of now.attributes) if (a.name !== "disabled" && old.getAttribute(a.name) !== a.value) old.setAttribute(a.name, a.value);
  // Compared with the previous wish, not with the page: a pressed button stays off until its action ends.
  if (!!was.disabled !== !!want.disabled) old.disabled = !!want.disabled;
  for (const k of new Set([...Object.keys(was), ...Object.keys(want)])) if (k.startsWith("on")) old[k] = want[k] || null;
  if ("checked" in want && old.checked !== want.checked) old.checked = want.checked;
  old.props = want;
  patch(old, [...now.childNodes]);
  if (choice !== false && old.value !== choice) old.value = choice;
}

export function patch(parent, ...kids) {
  const next = clean(kids).map(x => x instanceof Node ? x : new Text(x)), keys = new Set(next.map(x => x.key));
  for (const c of [...parent.childNodes]) if (c.key != null && !keys.has(c.key)) c.remove();
  const keyed = new Map(), free = [];
  for (const c of parent.childNodes) c.key != null ? keyed.set(c.key, c) : free.push(c);
  let at = parent.firstChild;
  for (const n of next) {
    let old = n.key != null ? keyed.get(n.key) : null;
    if (n.key == null) {
      const i = free.findIndex(c => c.nodeName === n.nodeName);
      if (i >= 0) old = free.splice(0, i + 1).pop();
    }
    if (old && old.nodeName !== n.nodeName) old = null;
    if (old) sync(old, n);
    const node = old || n;
    if (node === at) at = at.nextSibling; else parent.insertBefore(node, at);
  }
  while (at) { const c = at; at = at.nextSibling; c.remove(); }
}

// Plain line drawings on a 24 px grid.
const ICONS = {installed: "M6.500 5h11L21 13v6H3v-6zM3 13h18M7 16v.01M10.500 16v.01", favorite: "m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.600l6.200-.9z",
  all: "M7.500 6.500h9A5.500 5.500 0 0 1 22 12v3a2.800 2.800 0 0 1-5.100 1.600L15.500 15h-7l-1.400 1.600A2.800 2.800 0 0 1 2 15v-3a5.500 5.500 0 0 1 5.500-5.500zM6 11h4M8 9v4M15.500 12.500v.01M18 10v.01", native: "M12 8.200C9.500 6.200 4.500 7 4.500 12.200c0 4.300 2.700 8.800 5 8.800 1 0 1.600-.6 2.500-.6s1.500.6 2.500.6c2.300 0 5-4.500 5-8.800 0-5.200-5-6-7.500-4zM12 8.200c0-2.500 1-4.300 3.200-5.200",
  windows: "M4 4h16v16H4zM12 4v16M4 12h16", kill: "M12 3.500v8M7 6.500a7.500 7.500 0 1 0 10 0", good: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M8 12l3 3 5-6",
  issues: "M12 4 2.500 20h19zM12 10v4m0 3v.01", bad: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M9 9l6 6m0-6-6 6", works: "M7 4.500v15l12-7.500z", unlikely: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M8 12h8", anticheat: "M12 3 5 6v5.500c0 4.300 2.900 7.700 7 9.500 4.100-1.800 7-5.200 7-9.500V6zM9.500 9.500l5 5m0-5-5 5", unknown: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M9.500 9.500a2.500 2.500 0 1 1 2.500 3v1m0 3v.01",
  settings: "M4 7h9m4 0h3M4 17h3m4 0h9M13 5v4h4V5zM7 15v4h4v-4z",
  panes: "M3 3h8v8H3zM13 3h8v8h-8zM3 13h8v8H3zM13 13h8v8h-8z", close: "M6 6l12 12m0-12L6 18", numbers: "M4 19v-6m5 6V5m5 14v-9m5 9v-4",
  less: "m14 7-5 5 5 5", more: "m10 7 5 5-5 5", down: "m7 10 5 5 5-5", up: "m7 14 5-5 5 5", load: "M12 6v8m-3.500-3L12 14.500 15.500 11M9 18h6"};
export function icon(name) {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"), p = document.createElementNS(s.namespaceURI, "path");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("class", BRANDS[name] ? "icon brand" : "icon"); s.setAttribute("aria-hidden", "true"); p.setAttribute("d", BRANDS[name] || ICONS[name]);
  s.append(p);
  return s;
}
