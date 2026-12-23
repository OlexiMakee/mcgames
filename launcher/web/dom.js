// Builds page content and changes what is on the screen into it, touching only the differences.
// Every part of the page is a function "state -> elements"; `patch` keeps the elements that are already there,
// so pictures do not reload, fields keep their text and nothing blinks.

// All page content goes through text nodes: names and notes come from the web.
// `key` names an element that must stay itself when its neighbours change, such as one game's card.
export const el = (tag, props = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) /^(aria-|role$)/.test(k) ? e.setAttribute(k, v) : (e[k] = v);
  e.props = props;
  if (tracing) e.from = lines();
  e.append(...clean(kids));
  return e;
};

// While `draw` runs, every element notes which lines of the page's code made it. Too slow for every drawing.
let tracing = false;
export function trace(draw) {
  tracing = true;
  try {
    draw();
  } finally {
    tracing = false;
  }
}
// "settings.js:120" of the functions that led to the element, the closest first.
const lines = () =>
  (new Error().stack.match(/[\w-]+\.js:\d+/g) || []).filter(x => !/^(dom|report|state|app)\.js/.test(x)).slice(0, 5);

const clean = kids => kids.flat(9).filter(x => x != null && x !== false && x !== "");

function sync(old, now) {
  if (old.nodeType !== Node.ELEMENT_NODE) {
    if (old.data !== now.data) old.data = now.data;
    return;
  }
  const was = old.props || {},
    want = now.props || {},
    choice = old.nodeName === "SELECT" && now.value;
  for (const a of [...old.attributes])
    if (a.name !== "disabled" && !now.hasAttribute(a.name)) old.removeAttribute(a.name);
  for (const a of now.attributes)
    if (a.name !== "disabled" && old.getAttribute(a.name) !== a.value) old.setAttribute(a.name, a.value);
  // Compared with the previous wish, not with the page: a pressed button stays off until its action ends.
  if (!!was.disabled !== !!want.disabled) old.disabled = !!want.disabled;
  for (const k of new Set([...Object.keys(was), ...Object.keys(want)]))
    if (k.startsWith("on")) old[k] = want[k] || null;
  if ("checked" in want && old.checked !== want.checked) old.checked = want.checked;
  old.props = want;
  if (now.from) old.from = now.from;
  patch(old, [...now.childNodes]);
  if (choice !== false && old.value !== choice) old.value = choice;
}

export function patch(parent, ...kids) {
  const next = clean(kids).map(x => (x instanceof Node ? x : new Text(x))),
    keys = new Set(next.map(x => x.key));
  for (const c of [...parent.childNodes]) if (c.key != null && !keys.has(c.key)) c.remove();
  const keyed = new Map(),
    free = [];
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
    if (node === at) at = at.nextSibling;
    else parent.insertBefore(node, at);
  }
  while (at) {
    const c = at;
    at = at.nextSibling;
    c.remove();
  }
}
