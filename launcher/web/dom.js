// Builds page content and changes what is on the screen into it, touching only the differences.
// Every part of the page is a function "state -> elements"; `patch` keeps the elements that are already there,
// so pictures do not reload, fields keep their text and nothing blinks.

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
const ICONS = {installed: "M12 3v12m-5-5 5 5 5-5M4 20h16", favorite: "m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.600l6.200-.9z",
  all: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z", native: "M12 8.200C9.500 6.200 4.500 7 4.500 12.200c0 4.300 2.700 8.800 5 8.800 1 0 1.600-.6 2.500-.6s1.500.6 2.500.6c2.300 0 5-4.500 5-8.800 0-5.200-5-6-7.500-4zM12 8.200c0-2.500 1-4.300 3.200-5.200",
  windows: "M5 3.500h14v14H5zM12 3.500v14M5 10.500h14M3 20.500h18", kill: "M12 3.500v8M7 6.500a7.500 7.500 0 1 0 10 0", good: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M8 12l3 3 5-6",
  issues: "M12 4 2.500 20h19zM12 10v4m0 3v.01", bad: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M9 9l6 6m0-6-6 6", unknown: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M9.500 9.500a2.500 2.500 0 1 1 2.500 3v1m0 3v.01",
  tips: "M9 18h6m-5 3h4M12 3a6 6 0 0 0-3.500 10.900V15h7v-1.100A6 6 0 0 0 12 3", settings: "M4 7h9m4 0h3M4 17h3m4 0h9M13 5v4h4V5zM7 15v4h4v-4z",
  less: "m14 7-5 5 5 5", more: "m10 7 5 5-5 5", down: "m7 10 5 5 5-5", up: "m7 14 5-5 5 5"};
export function icon(name) {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"), p = document.createElementNS(s.namespaceURI, "path");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("class", "icon"); s.setAttribute("aria-hidden", "true"); p.setAttribute("d", ICONS[name]);
  s.append(p);
  return s;
}
