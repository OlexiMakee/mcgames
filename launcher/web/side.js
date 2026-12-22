// The side menu: views, facts about this Mac, settings, Kill all.
import {el, icon} from "./dom.js";
import {S, T, act, call, load, redraw, say, ui} from "./state.js";
import {day, loading} from "./format.js";
import {fade} from "./motion.js";
import {close} from "./game.js";

export const VIEWS = {
  favorite: g => g.favorite, installed: g => !!g.installed || loading(g.key), all: () => true,
  ...Object.fromEntries(["native", "good", "unknown", "bad"].map(v => [v, g => g.verdict === v])),
  issues: g => g.verdict === "issues" || g.verdict === "setup",
};

export function open(view) {
  ui.view = view; ui.query = ""; say("");
  // Settings and advice are about everything, not about the open game.
  if (ui.open && !(view in VIEWS)) close(); else redraw();
  document.querySelector("main").scrollTop = 0;
  fade(document.getElementById("grid"));
}

export function side() {
  const item = (id, name, n) => el("button", {key: id, onclick: () => open(id), "aria-current": ui.view === id}, icon(id), name, n != null && el("span", {}, String(n)));
  const group = names => Object.entries(names).map(([id, name]) => item(id, name, S.games.filter(VIEWS[id]).length));
  return [el("div", {id: "brand"}, "Mc'Games"),
    group(T.views), el("h2", {}, T.windowsGames), group(T.windowsViews),
    S.suggestions.length > 0 && el("div", {className: "gap"}, item("tips", T.tips, S.suggestions.length)),
    el("div", {className: "foot"}, machine(),
      el("p", {}, S.busy.refresh ? T.refreshing : S.refreshed ? T.refreshed(day(S.refreshed)) : T.noBase),
      el("div", {className: "pair"}, item("settings", T.settings), killAll()))];
}

function machine() {
  const hw = S.hardware, d = S.disk, big = n => Math.round(n / 1e9);
  const part = (name, lines) => [el("dt", {}, name), lines.map(x => el("dd", {}, x))];
  return el("dl", {id: "machine"},
    part(T.mac, [hw.chip, T.cores(hw.cpu_cores[0] + hw.cpu_cores[1], hw.gpu_cores), `${hw.ram_gb} ${T.gb} RAM, macOS ${hw.macos}`]),
    part(T.monitors, S.displays.map(T.displayName)),
    part(T.gamepads, S.gamepads.length ? S.gamepads.map(g => `${g.name}, ${g.cable ? T.cable : "Bluetooth"}`) : [T.noGamepads]),
    part(T.disk, [T.free(big(d.free), big(d.total))]),
    el("dd", {className: d.free < 5e10 ? "meter low" : "meter"}, el("i", {}, el("i", {style: `width:${Math.round(100 * (1 - d.free / d.total))}%`}))));
}

// Asks by turning into its own confirmation for five seconds: it closes games without saving.
let sure = 0;
function killAll() {
  const on = Date.now() < sure;
  return el("button", {className: on ? "kill on" : "kill", title: T.killNote, onclick: async ev => {
    if (!on) { sure = Date.now() + 5000; say(T.killNote); redraw(); setTimeout(redraw, 5100); return; }
    const b = ev.currentTarget;
    sure = 0; b.disabled = true;
    try { const r = await call("kill_all", {}); await load(); say(T.killed(r.result)); } catch (e) { say(T.error[e.code] || T.error.failed); }
    finally { b.disabled = false; redraw(); }
  }}, on ? T.killSure : T.kill);
}

// The strip at the bottom while something runs.
export function strip() {
  const r = S.running, name = key => S.games.find(g => g.key === key)?.name || key;
  const quit = key => el("button", {onclick: act("stop", {key}, () => T.stopping)}, T.stopGame);
  const rest = S.running_games.filter(k => k !== r?.key).map(k => [el("b", {}, name(k)), quit(k)]);
  if (!r) return S.starting ? [el("b", {}, name(S.starting)), el("span", {}, T.isStarting)] : rest;
  const l = r.live || {};
  return [el("b", {}, name(r.key)), el("span", {}, l.fps == null ? T.noFps : `${Math.round(l.fps)} FPS`),
    el("span", {}, `GPU ${l.gpu ?? "?"}%`), el("span", {}, `CPU ${l.cpu ?? "?"}%`), l.gpu_c && el("span", {}, `GPU ${l.gpu_c}°`), l.cpu_c && el("span", {}, `CPU ${l.cpu_c}°`),
    el("span", {className: "gap"}), el("button", {onclick: act("hud")}, S.overlay ? T.hudHide : T.hudShow), quit(r.key), rest];
}
