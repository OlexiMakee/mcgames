// The bar at the bottom: the running game, downloads, the stores' own programs, Kill all. Icons first; words on hover.
import {el} from "./dom.js";
import {icon} from "./icons.js";
import {S, T, act, redraw, ui} from "./state.js";
import {dlText, doing, loading, nameOf, ring, shortName} from "./format.js";
import {show} from "./game.js";

const tool = (sign, name, onclick, on) =>
  el("button", {className: "face" + (on ? " on" : ""), title: name, "aria-label": name, onclick}, icon(sign));
// Ends the running game.
const quit = key =>
  tool(
    "close",
    T.stopGame,
    act("stop", {key}, () => T.stopping),
  );

// Left side of the bottom bar: the game that starts or runs, and what it waits for.
function game() {
  const r = S.running,
    rest = S.running_games.filter(k => k !== r?.key).map(k => [el("b", {}, nameOf(k)), quit(k)]);
  if (!r)
    return S.starting
      ? [
          ring(null, S.steam_asks ? "asks" : ""),
          el("b", {}, nameOf(S.starting)),
          el("span", {}, S.steam_asks ? T.steamAsks : T.isStarting),
        ]
      : rest;
  const l = r.live || {};
  return [
    el("b", {}, nameOf(r.key)),
    el("span", {}, l.fps == null ? T.noFps : `${Math.round(l.fps)} FPS`),
    el("span", {}, `GPU ${l.gpu ?? "?"}%`),
    el("span", {}, `CPU ${l.cpu ?? "?"}%`),
    l.gpu_c && el("span", {}, `GPU ${l.gpu_c}°`),
    l.cpu_c && el("span", {}, `CPU ${l.cpu_c}°`),
    tool("numbers", S.overlay ? T.hudHide : T.hudShow, act("hud"), S.overlay),
    quit(r.key),
    rest,
  ];
}

// An icon that opens a small card above itself while the pointer or the keyboard is on it.
const chip = (key, name, look, face, card, onclick) =>
  el(
    "div",
    {key, className: "chip " + look},
    el("button", {className: "face", "aria-label": name, onclick}, face),
    el("div", {className: "pop"}, el("div", {}, el("h3", {}, name), card)),
  );
const line = (text, soft) => el("p", {className: soft ? "soft" : ""}, text);

// A download or a removal on the left side: a ring, the game and the state in words. From the third one on only the ring,
// the rest is in its card. A press opens the game's page.
function job(key, i) {
  const now = doing(key);
  return chip(
    "job-" + key,
    `${shortName(key)}: ${now.text}`,
    "load job",
    [ring(now.p, now.look), i < 2 && el("b", {}, shortName(key)), i < 2 && el("span", {}, now.text)],
    [line(loading(key) ? dlText(key) : S.removing[key] === "asks" ? T.uninstallSteam : T.removingNow)],
    () => ui.open !== key && show(key),
  );
}

// A store's program in the bottom bar: is it open, what for, open or close it.
function client(c) {
  const why = w => T.why_open[w.code](w.key && shortName(w.key));
  const alert = c.why.some(w => w.code === "asks" || w.code === "sign_in");
  return chip(
    c.id,
    T.app[c.id],
    [c.on && "on", alert && "alert", c.opening && "opening"].filter(Boolean).join(" "),
    [
      c.opening && ring(),
      icon(c.id.replace("mac_", "")),
      el("span", {className: "side"}, icon(c.side === "mac" ? "native" : "panes")),
    ],
    [
      c.opening
        ? line(T.clientOpening(T.app[c.id]))
        : c.on
          ? c.why.filter(w => w.code !== "open" || c.why.length < 2).map(w => line(why(w)))
          : line(c.away ? T.clientAway : T.clientOff),
      c.on && T.clientNote[c.id] && line(T.clientNote[c.id], true),
      c.on && line(T.clientMemory((c.mb / 1024).toLocaleString(T.locale, {maximumFractionDigits: 1})), true),
      clientButtons(c),
    ],
  );
}

// A program that a game or a download needs cannot be closed from here.
export function clientButtons(c) {
  const used = c.why.some(w => ["game", "starting", "download"].includes(w.code));
  return el(
    "div",
    {className: "row"},
    el(
      "button",
      {
        disabled: !c.free || c.opening,
        title: c.free ? "" : T.clientWait,
        onclick: act("open_client", {id: c.id}, () => T.clientOpening(T.app[c.id])),
      },
      T.clientOpen,
    ),
    c.id === "steam" &&
      c.on &&
      S.clients.some(x => x.id === "mac_steam" && x.away) &&
      el(
        "button",
        {
          disabled: used,
          title: used ? T.clientUsed : "",
          onclick: act("open_client", {id: "mac_steam"}, () => T.clientOpening(T.app.mac_steam)),
        },
        T.macSteamBack,
      ),
    c.on &&
      el(
        "button",
        {
          disabled: used,
          title: used ? T.clientUsed : "",
          onclick: act("close_client", {id: c.id}, () => T.clientClosing(T.app[c.id])),
        },
        T.clientClose,
      ),
  );
}

// The Mac from the controller: a press turns it on and off, the card says what it does now.
function remote() {
  const {on, status} = S.remote,
    now = on ? status : "off";
  return chip(
    "remote",
    T.remote,
    [on && "on", on && now !== "works" && "alert"].filter(Boolean).join(" "),
    icon("pad"),
    [
      line(T.remoteState[now]),
      line(T.remoteNote, true),
      now === "denied" && el("div", {className: "row"}, el("button", {onclick: act("remote_settings")}, T.micChange)),
    ],
    act("config", {remote: !on}),
  );
}

// The bottom bar.
export function strip() {
  const jobs = [...Object.keys(S.removing), ...Object.keys(S.downloads).filter(k => loading(k) && !S.removing[k])];
  return [
    el("div", {key: "remote", className: "chips jobs"}, remote()),
    el("div", {key: "game", className: "now"}, game()),
    el("div", {key: "jobs", className: "chips jobs"}, jobs.map(job)),
    el("div", {key: "chips", className: "chips"}, S.clients.map(client), el("hr"), killAll()),
  ];
}

// Asks by turning into its own confirmation for five seconds: it closes games without saving.
let sure = 0;
function killAll() {
  const on = Date.now() < sure;
  const askFirst = () => {
    sure = Date.now() + 5000;
    redraw();
    setTimeout(redraw, 5100);
  };
  const kill = ev => {
    sure = 0;
    return act("kill_all", {}, n => T.killed(n))(ev);
  };
  return chip(
    "kill",
    on ? T.killSure : T.kill,
    on ? "load sure" : "load",
    icon("kill"),
    [line(T.killNote)],
    on ? kill : askFirst,
  );
}
