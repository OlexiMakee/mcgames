// The side menu: views, facts about this Mac, settings, Kill all.
import {el, icon} from "./dom.js";
import {S, T, act, call, load, put, redraw, say, ui} from "./state.js";
import {day, loading} from "./format.js";
import {fade, glide} from "./motion.js";
import {close} from "./game.js";

export const VIEWS = {
  favorite: g => g.favorite, installed: g => !!g.installed || loading(g.key), all: () => true,
  ...Object.fromEntries(["native", "works", "good", "unlikely", "anticheat", "unknown", "bad"].map(v => [v, g => g.verdict === v])),
  issues: g => g.verdict === "issues" || g.verdict === "setup",
};

export function open(view) {
  ui.view = view; ui.query = ""; say("");
  // Settings are about everything, not about the open game.
  if (ui.open && !(view in VIEWS)) close(); else redraw();
  document.querySelector("main").scrollTop = 0;
  fade(document.getElementById("grid"));
}

// Open it shows names and numbers, closed only the icons; they stay where they are, so nothing jumps.
export function side() {
  const row = (id, name, more = {}, ...rest) => el("button", {key: id, title: S.sidebar ? "" : name, "aria-label": name, onclick: () => open(id), ...more}, icon(more.icon || id), el("span", {className: "name"}, name), rest);
  const item = (id, name, n, more) => row(id, name, {"aria-current": ui.view === id, ...more}, n != null && el("span", {className: "n"}, String(n)));
  const group = names => Object.entries(names).map(([id, name]) => item(id, name, S.games.filter(VIEWS[id]).length));
  const {native, ...mine} = T.views, fold = S.sidebar ? T.fold : T.unfold;
  return [el("div", {id: "brand"},
      el("button", {title: fold, "aria-label": fold, "aria-expanded": !!S.sidebar, onclick: () => flip("sidebar", true)}, icon(S.sidebar ? "less" : "more")), el("span", {className: "name"}, "McGames")),
    group(mine), el("hr"), group({native}),
    el("h2", {title: S.sidebar ? "" : T.windowsGames}, icon("windows"), el("span", {className: "name"}, T.windowsGames)), group(Object.fromEntries(Object.entries(T.windowsViews).filter(([id]) => id !== "bad" || S.games.some(VIEWS.bad)))),
    el("div", {className: "foot"}, machine()), el("div", {className: "stay"},
      item("settings", T.settings), killAll(row))];
}

// Remembered between starts. The page changes at once and does not wait for the answer.
export function flip(key, moves) {
  const on = !S[key], change = () => { put({[key]: on}); redraw(); };
  moves ? glide(change) : change();
  call("config", {[key]: on}).catch(() => {});
}

// Facts about this Mac: two lines, and the rest on demand.
function machine() {
  const hw = S.hardware, d = S.disk, big = n => Math.round(n / 1e9), lines = list => list.map(x => el("p", {}, x));
  return el("div", {id: "machine", className: S.mac_info ? "open" : ""},
    el("button", {"aria-expanded": !!S.mac_info, onclick: () => flip("mac_info")},
      el("span", {}, el("b", {}, hw.chip), lines([T.cores(hw.cpu_cores[0] + hw.cpu_cores[1], hw.gpu_cores), `${hw.ram_gb} ${T.gb} RAM`])), icon(S.mac_info ? "down" : "up")),
    el("div", {className: "more"}, el("div", {}, lines([`macOS ${hw.macos}`, ...S.displays.map(T.displayName),
        `${T.gamepad}: ${S.gamepads.map(g => g.name + (g.cable ? "" : ", Bluetooth")).join("; ") || T.noGamepad}`, T.free(big(d.free), big(d.total))]),
      el("div", {className: d.free < 5e10 ? "meter low" : "meter"}, el("i", {}, el("i", {style: `width:${Math.round(100 * (1 - d.free / d.total))}%`}))),
      lines([S.busy.refresh ? T.refreshing : S.refreshed ? T.refreshed(day(S.refreshed)) : T.noBase]))));
}

// Asks by turning into its own confirmation for five seconds: it closes games without saving.
let sure = 0;
function killAll(row) {
  const on = Date.now() < sure;
  return row("kill", on ? T.killSure : T.kill, {className: on ? "sure" : "", onclick: async ev => {
    if (!on) { sure = Date.now() + 5000; say(T.killNote); redraw(); setTimeout(redraw, 5100); return; }
    const b = ev.currentTarget;
    sure = 0; b.disabled = true;
    try { const r = await call("kill_all", {}); await load(); say(T.killed(r.result)); } catch (e) { say(T.error[e.code] || T.error.failed); }
    finally { b.disabled = false; redraw(); }
  }});
}

// The strip at the bottom while something runs.
export function strip() {
  const r = S.running, name = key => S.games.find(g => g.key === key)?.name || key;
  const quit = key => el("button", {onclick: act("stop", {key}, () => T.stopping)}, T.stopGame);
  const rest = S.running_games.filter(k => k !== r?.key).map(k => [el("b", {}, name(k)), quit(k)]);
  if (!r) return S.starting ? [el("b", {}, name(S.starting)), el("span", {}, S.steam_asks ? T.steamAsks : T.isStarting)] : rest;
  const l = r.live || {};
  return [el("b", {}, name(r.key)), el("span", {}, l.fps == null ? T.noFps : `${Math.round(l.fps)} FPS`),
    el("span", {}, `GPU ${l.gpu ?? "?"}%`), el("span", {}, `CPU ${l.cpu ?? "?"}%`), l.gpu_c && el("span", {}, `GPU ${l.gpu_c}°`), l.cpu_c && el("span", {}, `CPU ${l.cpu_c}°`),
    el("span", {className: "gap"}), el("button", {onclick: act("hud")}, S.overlay ? T.hudHide : T.hudShow), quit(r.key), rest];
}
