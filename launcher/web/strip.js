// The bar at the bottom: the running game, downloads, and the stores' own programs. Icons first; words on hover.
import {el, icon} from "./dom.js";
import {S, T, act} from "./state.js";
import {dlText, loading, nameOf, shortName} from "./format.js";

const tool = (sign, name, onclick, on) => el("button", {className: "face" + (on ? " on" : ""), title: name, "aria-label": name, onclick}, icon(sign));
const quit = key => tool("close", T.stopGame, act("stop", {key}, () => T.stopping));

function game() {
  const r = S.running, rest = S.running_games.filter(k => k !== r?.key).map(k => [el("b", {}, nameOf(k)), quit(k)]);
  if (!r) return S.starting ? [el("b", {}, nameOf(S.starting)), el("span", {}, S.steam_asks ? T.steamAsks : T.isStarting)] : rest;
  const l = r.live || {};
  return [el("b", {}, nameOf(r.key)), el("span", {}, l.fps == null ? T.noFps : `${Math.round(l.fps)} FPS`),
    el("span", {}, `GPU ${l.gpu ?? "?"}%`), el("span", {}, `CPU ${l.cpu ?? "?"}%`), l.gpu_c && el("span", {}, `GPU ${l.gpu_c}°`), l.cpu_c && el("span", {}, `CPU ${l.cpu_c}°`),
    tool("numbers", S.overlay ? T.hudHide : T.hudShow, act("hud"), S.overlay), quit(r.key), rest];
}

// An icon that opens a small card above itself while the pointer or the keyboard is on it.
const chip = (key, name, look, face, ...card) => el("div", {key, className: "chip " + look},
  el("button", {className: "face", "aria-label": name}, face), el("div", {className: "pop"}, el("div", {}, el("h3", {}, name), card)));
const line = (text, soft) => el("p", {className: soft ? "soft" : ""}, text);

function download(key) {
  const p = Math.floor(Math.min(100, S.downloads[key].percent || 0));
  return chip("dl-" + key, shortName(key), "load", [el("i", {className: "ring", style: `--p:${p}`}), icon("load")], line(dlText(key)));
}

function client(c) {
  const why = w => T.why_open[w.code](w.key && shortName(w.key)), used = c.why.some(w => ["game", "starting", "download"].includes(w.code));
  const alert = c.why.some(w => w.code === "asks" || w.code === "sign_in");
  return chip(c.id, T.app[c.id], (c.on ? alert ? "on alert" : "on" : ""), [icon(c.id.replace("mac_", "")), c.side === "mac" && el("span", {className: "side"}, icon("native"))],
    c.on ? c.why.filter(w => w.code !== "open" || c.why.length < 2).map(w => line(why(w))) : line(T.clientOff), (c.on || c.id === "gog") && T.clientNote[c.id] && line(T.clientNote[c.id], true),
    c.on && line(T.clientMemory((c.mb / 1024).toLocaleString(T.locale, {maximumFractionDigits: 1})), true), clientButtons(c, used));
}

export const clientButtons = (c, used) => el("div", {className: "row"},
  el("button", {disabled: !c.free, title: c.free ? "" : T.clientWait, onclick: act("open_client", {id: c.id}, () => T.clientOpening(T.app[c.id]))}, T.clientOpen),
  c.on && el("button", {disabled: used, title: used ? T.clientUsed : "", onclick: act("close_client", {id: c.id}, () => T.clientClosing(T.app[c.id]))}, T.clientClose));

export function strip() {
  const loads = Object.keys(S.downloads).filter(loading);
  if (!S.clients.length && !loads.length && !S.running && !S.starting && !S.running_games.length) return null;
  return [el("div", {key: "game", className: "now"}, game()), el("div", {key: "chips", className: "chips"}, loads.map(download), loads.length > 0 && S.clients.length > 0 && el("hr"), S.clients.map(client))];
}
