// The window from a controller: arrows or the left stick walk over the buttons, Cross presses, Circle goes back,
// L1 and R1 change the view, the right stick scrolls. Works only while this window is in front, so a game that covers
// it keeps the controller to itself.
import {S, T, ui} from "./state.js";
import {choice} from "./confirm.js";
import {VIEWS, open} from "./side.js";

const WAIT = 380, // Before a held arrow repeats, then every STEP
  STEP = 110,
  EDGE = 0.55, // How far a stick must go to count as an arrow
  CROSS = 0,
  CIRCLE = 1,
  L1 = 4,
  R1 = 5,
  ARROWS = {12: "up", 13: "down", 14: "left", 15: "right"};
const PARTS = "dialog,#side,#panel,#run,main",
  TARGETS = "button:enabled,a[href],select:enabled,input[type=checkbox]:enabled";

let last = null, // Where the person was, also after the page has drawn itself anew
  under = null, // The same in the page itself, to return to from a question over it
  spot = null, // Its place, for when the element itself is gone
  card = null; // The game to return to from its page

const scope = () => [...document.querySelectorAll("dialog[open]")].pop() || document;
const seen = e =>
  e.checkVisibility({visibilityProperty: true, opacityProperty: true}) && e.getBoundingClientRect().width;
const targets = () => [...scope().querySelectorAll(TARGETS)].filter(seen);
const inWindow = r => r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth;

function take(e) {
  if (!e) return;
  document.body.classList.add("pad");
  e.focus({preventScroll: true});
  e.scrollIntoView({block: "nearest", inline: "nearest"});
  last = e;
  if (!e.closest("dialog")) under = e;
  spot = e.getBoundingClientRect();
}

// The element with the focus; one that only waits for an answer of the program keeps its place.
function here() {
  const now = document.activeElement,
    box = scope();
  if (now && now !== document.body && box.contains(now) && now.matches(TARGETS)) return now;
  return last?.isConnected && box.contains(last) && seen(last) ? last : null;
}

// Where to begin: the open game, else the first card or button in sight.
function start() {
  const box = scope(),
    first = q =>
      [...box.querySelectorAll(q)].find(e => e.matches(TARGETS) && seen(e) && inWindow(e.getBoundingClientRect()));
  if (box !== document) return first(TARGETS);
  return (
    (ui.open && first("#panel .row button")) ||
    first("main .card") ||
    first("main button, main select") ||
    first(TARGETS)
  );
}

// The gap between two boxes: along the way and beside it. Rows stand closer than columns, so a step
// to the side of a row costs more. null = not in that direction.
function distance(from, to, way) {
  const flat = way === "left" || way === "right",
    [a, b, c, d] = flat ? ["left", "right", "top", "bottom"] : ["top", "bottom", "left", "right"],
    ahead = way === "right" || way === "down" ? to[a] - from[b] : from[a] - to[b],
    middle = r => (r[a] + r[b]) / 2,
    forward = way === "right" || way === "down" ? middle(to) - middle(from) : middle(from) - middle(to);
  if (forward <= 1 || ahead < -Math.min(from[b] - from[a], to[b] - to[a]) / 2) return null;
  const aside = Math.max(0, to[c] - from[d], from[c] - to[d]),
    shift = Math.abs((to[c] + to[d]) / 2 - (from[c] + from[d]) / 2);
  return Math.max(0, ahead) + aside * (flat ? 3 : 0.7) + shift * 0.1;
}

// The nearest element that way: first in the same part of the window, which may scroll, then in the others in sight.
function walk(way) {
  const now = here();
  if (!now && !spot) return take(start());
  if (now && now !== document.activeElement && !now.disabled) return take(now);
  const from = now ? now.getBoundingClientRect() : spot,
    part = now?.closest(PARTS),
    best = list =>
      list
        .map(e => [e, distance(from, e.getBoundingClientRect(), way)])
        .filter(x => x[1] != null)
        .sort((a, b) => a[1] - b[1])[0]?.[0];
  const all = targets().filter(e => e !== now),
    near = all.filter(e => e.closest(PARTS) === part),
    far = all.filter(e => e.closest(PARTS) !== part && inWindow(e.getBoundingClientRect()));
  take(best(near) || best(far) || (now ? null : start()));
}

// A page that is still on its way gets the focus when it is there, unless the person has moved on.
function soon(find, tries = 40) {
  const was = last,
    e = find();
  if (e) take(e);
  else if (tries && last === was) setTimeout(() => last === was && soon(find, tries - 1), 50);
}

// The page may not open the system's list from a controller, so the same choices are shown as buttons.
async function choose(select) {
  const value = await choice(select.getAttribute("aria-label") || T.padMenu, [...select.options], select.value);
  const now = select.isConnected ? select : here();
  if (value != null && value !== select.value) {
    select.value = value;
    select.dispatchEvent(new Event("change", {bubbles: true}));
  }
  take(now);
}

function press() {
  const e = here();
  if (!e) return take(start());
  if (e.disabled) return;
  take(e);
  if (e.nodeName === "SELECT") return choose(e);
  const key = e.classList.contains("card") ? e.key : null,
    had = scope();
  if (key) card = key;
  e.click();
  // Until the page of the game has slid in, its buttons do not take the focus.
  const play = () => [...document.querySelectorAll("#panel .row button:enabled")].find(seen);
  if (key && ui.open === key) soon(() => ui.detail?.key === key && play());
  // A question has appeared: its first button, which is always the harmless one. Or it was answered.
  else setTimeout(() => scope() !== had && take(had === document || !under?.isConnected ? start() : under), 60);
}

const cardOf = key => [...document.querySelectorAll("main .card")].find(e => e.key === key);

// One step back: the question, the page of the game, then the side menu.
function back(close) {
  const box = scope();
  if (box !== document) {
    box.dispatchEvent(new Event("cancel"));
    return setTimeout(() => scope() === document && take(under?.isConnected ? under : start()), 60);
  }
  if (ui.open) {
    const key = ui.open;
    close();
    return take(cardOf(key) || cardOf(card) || start());
  }
  take(document.querySelector("#side [aria-current=true]"));
}

// The next view of the side menu, in the order in which it is drawn.
function turn(by) {
  if (scope() !== document) return;
  const names = [...document.querySelectorAll("#side button")]
      .map(e => e.key)
      .filter(k => k in VIEWS || k === "settings"),
    at = names.indexOf(ui.view);
  open(names[(at + by + names.length) % names.length]);
  last = spot = null;
  take(start());
}

function scroll(y) {
  const box = here()?.closest("dialog,#side,#panel,main") || document.querySelector("main");
  box.scrollTop += y;
}

// What the controllers say now: names of what is held. Several count as one: Steam may add a copy.
function held(pads) {
  const now = new Set();
  for (const p of pads) {
    if (!p?.connected || p.mapping !== "standard") continue;
    p.buttons.forEach((b, i) => b.pressed && now.add(ARROWS[i] || i));
    const [x, y] = p.axes;
    if (Math.max(Math.abs(x), Math.abs(y)) > EDGE)
      now.add(Math.abs(x) > Math.abs(y) ? (x > 0 ? "right" : "left") : y > 0 ? "down" : "up");
  }
  return now;
}

export function pad(close) {
  const does = {
    ...Object.fromEntries(Object.values(ARROWS).map(way => [way, () => walk(way)])),
    [CROSS]: press,
    [CIRCLE]: () => back(close),
    [L1]: () => turn(-1),
    [R1]: () => turn(1),
  };
  let before = null, // null = this window was not in front: what is held now was pressed for something else
    next = 0,
    on = false;
  const look = time => {
    const pads = [...navigator.getGamepads()].filter(Boolean);
    if (!pads.length) return void (on = false);
    if (!document.hasFocus() || document.hidden) {
      before = null;
      return setTimeout(() => requestAnimationFrame(look), 200);
    }
    const now = held(pads);
    if (S && before)
      for (const x of now) {
        const fresh = !before.has(x);
        if (!does[x] || (!fresh && (typeof x === "number" || time < next))) continue;
        next = time + (fresh ? WAIT : STEP);
        does[x]();
      }
    const y = Math.max(
      -1,
      Math.min(
        1,
        pads.reduce((n, p) => n + (p.mapping === "standard" ? p.axes[3] || 0 : 0), 0),
      ),
    );
    if (before && Math.abs(y) > 0.2) scroll(y * 22);
    before = now;
    requestAnimationFrame(look);
  };
  const begin = () => {
    if (!on) requestAnimationFrame(look);
    on = true;
  };
  addEventListener("gamepadconnected", begin);
  if ([...navigator.getGamepads()].some(Boolean)) begin();
  // The mouse takes over: no frame around a button that nobody chose.
  addEventListener("mousedown", () => document.body.classList.remove("pad"), true);
}
