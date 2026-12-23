// Puts the parts of the page together and keeps them up to date.
import {patch, el} from "./dom.js";
import {$, S, T, act, call, flip, load, onChange, put, redraw, say, ui} from "./state.js";
import {VIEWS, side} from "./side.js";
import {strip} from "./strip.js";
import {isPage, library} from "./library.js";
import {close, panel} from "./game.js";
import {ask} from "./ask.js";
import {listen} from "./report.js";
import {setupLeft} from "./setup.js";
import {pad} from "./pad.js";
import {STORES} from "./i18n.js";

const night = matchMedia("(prefers-color-scheme: dark)");

function look() {
  const t = S.config,
    root = document.documentElement;
  root.dataset.theme = t.theme !== "auto" ? t.theme : night.matches ? t.theme_dark : t.theme_light;
  root.lang = S.lang;
  document.body.classList.toggle("side-open", S.sidebar);
}

// Top row of the library: search, store, order.
function bar() {
  $("q").placeholder = T.search;
  $("q").setAttribute("aria-label", T.search);
  if ($("q").value !== ui.query) $("q").value = ui.query;
  patch(
    $("store"),
    Object.entries({"": T.stores, ...STORES}).map(([id, name]) => el("option", {value: id}, name)),
  );
  $("store").setAttribute("aria-label", T.store);
  $("store").value = ui.store;
  // Mac games have no compatibility score to sort by.
  patch(
    $("sort"),
    Object.entries(T.sorts)
      .filter(([id]) => id !== "score" || ui.view !== "native")
      .map(([id, name]) => el("option", {value: id}, name)),
  );
  $("sort").setAttribute("aria-label", T.sort);
  $("sort").value = S.config.sort;
  $("bar").hidden = isPage();
}

// An empty part hides its box.
const fill = (id, content) => {
  const some = [content].flat(9).some(Boolean);
  $(id).hidden = !some;
  patch($(id), some ? content : []);
};

function draw() {
  look();
  bar();
  const page = library();
  patch($("side"), side());
  patch($("title"), el("h1", {}, page.name), page.count && el("p", {}, page.count));
  fill("ask", ask());
  patch($("grid"), page.content);
  patch($("panel"), panel());
  fill("run", strip());
}

// Only what changed is asked for again, and a window behind a game does nothing at all.
let seen = "";
// What runs, downloads and programs, every two seconds; the whole library only when something in it changed.
async function poll() {
  if (document.hidden) return;
  try {
    const now = await call("live"),
      text = JSON.stringify(now),
      failed = S.start_error?.code;
    if (text === seen) return;
    const full =
      now.stamp !== S.stamp ||
      !!S.busy.refresh !== !!now.busy.refresh ||
      !!S.setup_job !== !!now.setup_job ||
      S.running?.id !== now.running?.id ||
      JSON.stringify(S.component?.stage) !== JSON.stringify(now.component?.stage);
    seen = text;
    put(now);
    if (now.start_error && now.start_error.code !== failed) say(T.error[now.start_error.code]);
    full ? await load() : redraw();
  } catch {
    seen = ""; /* the app window reports a stopped server */
  }
}

// Search covers the whole library, so the list must not stay under a narrower name such as "Installed".
$("q").oninput = () => {
  ui.query = $("q").value;
  if (ui.query.trim()) ui.view = "all";
  redraw();
};
$("store").onchange = () => {
  ui.store = $("store").value;
  redraw();
};
$("sort").onchange = e => act("config", {sort: e.target.value})();
night.onchange = () => S && look();
document.addEventListener("visibilitychange", poll);
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && !document.querySelector("dialog")) close();
});
document.addEventListener("contextmenu", e => {
  if (!e.target.closest("input")) e.preventDefault();
});
document.addEventListener("toggle-side", () => flip("sidebar", true)); // From the app's View menu

onChange(draw);
listen();
pad(close);
await load();
if (!S.games.some(VIEWS.installed)) {
  ui.view = "all";
  redraw();
}
if (!S.games.length && S.busy.refresh && !setupLeft()) say(T.building);
requestAnimationFrame(() => document.body.classList.add("ready"));
setInterval(poll, 2000);
