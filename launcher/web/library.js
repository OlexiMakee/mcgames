// The middle of the window: the game to continue, the cards, advice.
import {el} from "./dom.js";
import {S, T, act, ui} from "./state.js";
import {art, day, download, isRunning, loading, nameOf, time, translator} from "./format.js";
import {VIEWS} from "./side.js";
import {settings} from "./settings.js";
import {guide} from "./setup.js";
import {show} from "./game.js";

// The score says how well a Windows game runs here, so Mac games go after them.
const points = g => g.where === "windows" ? g.score ?? -1 : -2;
const SORT = {hours: (a, b) => b.minutes - a.minutes, name: () => 0, score: (a, b) => points(b) - points(a) || b.minutes - a.minutes};
export const isPage = () => ui.view === "settings" || ui.view === "tips";

function games() {
  const q = ui.query.trim().toLowerCase();
  return S.games.filter(q ? () => true : VIEWS[ui.view]).filter(g => (!ui.store || g.store === ui.store) && g.name.toLowerCase().includes(q))
    .sort((a, b) => isRunning(b) - isRunning(a) || loading(b.key) - loading(a.key) || SORT[S.config.sort](a, b) || a.name.localeCompare(b.name));
}

function status(g) {
  if (S.removing === g.key) return T.removing;
  if (S.starting === g.key) return T.isStarting;
  if (isRunning(g)) return T.isRunning;
  if (loading(g.key) || g.installed && !g.installed.ready) return T.loading;
  return g.installed ? T.isInstalled : g.score != null ? `${g.score}/100` : "";
}

const card = g => el("button", {key: g.key, className: isRunning(g) ? "card on" : "card", onclick: () => show(g.key), "aria-pressed": ui.open === g.key},
  art(g), loading(g.key) && download(g.key, true),
  el("div", {}, el("b", {title: g.name}, g.name),
    el("span", {className: "meta"}, el("span", {className: "v " + g.verdict}, T.verdict[g.verdict]), el("span", {className: isRunning(g) ? "live" : ""}, status(g)))));

// -> {name, count, content}
export function library() {
  if (ui.view === "settings") return {name: T.settings, content: settings()};
  if (ui.view === "tips") return {name: T.tips, content: S.suggestions.length ? el("div", {className: "form"}, S.suggestions.map(s => tip(s, true))) : el("p", {className: "empty"}, T.noTips)};
  const list = games(), first = ui.query.trim() ? null : guide();
  return {name: T.views[ui.view] || T.windowsViews[ui.view], count: T.count(list.length),
    content: [first, list.length ? list.map(card) : !first && el("p", {className: "empty"}, T.none)]};
}

// The running game, else the installed one played last: the usual next step is one click away.
export function hero() {
  const ready = S.games.filter(g => g.installed?.ready);
  const g = S.games.find(isRunning) || ready.filter(x => x.last).sort((a, b) => b.last.start - a.last.start)[0];
  if (ui.view !== "installed" || ui.query.trim() || !g) return null;
  const on = S.running_games.includes(g.key), wait = S.starting === g.key;
  return [el("div", {key: g.key, className: "cover"}, art(g)),
    el("div", {className: "text"}, el("h2", {}, g.name),
      el("p", {}, wait ? T.isStarting : on ? T.isRunning : [T.lastPlayed(day(g.last.start)), g.minutes >= 60 && T.played(time(g.minutes * 60))].filter(Boolean).join(", "))),
    el("div", {className: "row"}, on ? el("button", {className: "main", onclick: act("stop", {key: g.key}, () => T.stopping)}, T.stopGame)
        : el("button", {className: "main", disabled: !!S.starting, onclick: act("launch", {key: g.key, replace: false}, () => T.starting(g.name))}, wait ? T.isStarting : T.play),
      el("button", {onclick: () => show(g.key)}, T.details))];
}

export function tip(s, withName) {
  const ch = s.change, name = ch?.graphicsBackend && translator(ch.graphicsBackend), level = ch?.level && T.level[ch.level];
  return el("div", {key: s.id, className: "tip"}, withName && el("b", {}, nameOf(s.key)), el("p", {}, T.tip[s.code](s.facts, name, level)),
    el("div", {className: "row"},
      ch && el("button", {className: "main", onclick: act("suggestion", {id: s.id, accept: true}, () => T.applied)}, ch.rollback ? T.rollback : T.apply),
      el("button", {onclick: act("suggestion", {id: s.id, accept: false})}, ch ? T.no : T.ok)));
}
