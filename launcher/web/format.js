// Names, numbers and small questions about a game that several parts of the page share.
import {BACKENDS, STORES} from "./i18n.js";
import {el} from "./dom.js";
import {icon} from "./icons.js";
import {S, T, act} from "./state.js";

// Length of play in hours and minutes.
export const time = s =>
  s < 60
    ? `${s} ${T.sec}`
    : s < 3600
      ? `${Math.round(s / 60)} ${T.min}`
      : `${(s / 3600).toLocaleString(T.locale, {maximumFractionDigits: 1})} ${T.hour}`;
// Date in the language of the page, only the time for today.
export const day = t =>
  new Date(t * 1000).toLocaleString(T.locale, {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"});
// The date; without one the hours, which Epic does count.
export function lastPlayed(g) {
  if (!g.played_at) return g.minutes ? T.played(time(g.minutes * 60)) : T.neverPlayed;
  const d = new Date(g.played_at * 1000),
    now = new Date();
  if (d.toDateString() === now.toDateString())
    return T.lastPlayed(d.toLocaleTimeString(T.locale, {hour: "2-digit", minute: "2-digit"}));
  return T.lastPlayed(
    d.toLocaleDateString(T.locale, {
      day: "numeric",
      month: "short",
      year: d.getFullYear() === now.getFullYear() ? undefined : "numeric",
    }),
  );
}
// Bytes as GB.
export const gb = n => (n / 1e9).toLocaleString(T.locale, {maximumFractionDigits: 1});
// Name of the translator from DirectX to Metal.
export const translator = n => BACKENDS[n] || T.standard;
export const isRunning = g => S.running_games.includes(g.key) || S.starting === g.key;
// Where the game runs, where it was bought and which launcher it starts through. The list itself comes from the rules.
const MARK = {mac: "native", windows: "panes"};
const markName = id => ({mac: "Mac", windows: "Windows"})[id] || STORES[id] || T.app[id];
// `shop`: the mark of the store is a button that opens the game's page there.
export const marks = (g, shop) =>
  el(
    "span",
    {
      className: "marks",
      role: shop ? "group" : "img",
      "aria-label": g.marks.map(markName).join(", "),
      title: g.marks.map(markName).join(", "),
    },
    g.marks.map(id =>
      shop && STORES[id]
        ? el(
            "button",
            {
              className: "shop",
              title: T.openShop(STORES[id]),
              "aria-label": T.openShop(STORES[id]),
              onclick: act("shop", {key: g.key}, name => T.shopOpening(STORES[id], !!name)),
            },
            icon(id),
          )
        : icon(MARK[id] || id),
    ),
  );
// Something goes on: a quiet turning ring, or one that fills when the share is known. Words beside it say what.
export const ring = (p, look = "") =>
  el("i", {className: `ring ${p == null ? "turns" : ""} ${look}`, style: p == null ? "" : `--p:${p}`});
const DOING = {works: "removing", asks: "removingAsks"};
export const removing = key => T[DOING[S.removing[key]]];
const share = key => Math.floor(Math.min(100, S.downloads[key].percent || 0));
// What happens to a game now besides playing: {text, p, look}, or null. A share is shown only when the store tells one.
export function doing(key) {
  if (S.removing[key]) return {text: removing(key), look: S.removing[key] === "asks" ? "asks" : ""};
  if (S.starting === key) return S.steam_asks ? {text: T.startAsks, look: "asks"} : {text: T.isStarting};
  if (!loading(key)) return null;
  const d = S.downloads[key],
    known = d.total && d.done;
  if (d.idle) return {text: known ? `${T.loadIdle}, ${share(key)}%` : T.loadIdle, p: share(key)};
  return known ? {text: `${T.loading} ${share(key)}%`, p: share(key)} : {text: T.loading};
}
export const loading = key => !!S.downloads[key] && !S.downloads[key].stopped;
export const nameOf = key => S.games.find(g => g.key === key)?.name || key;
export const shortName = key => nameOf(key).split(/: | [—–-] /)[0];

const LANG_CODE = {"zh-CN": "zh-Hans", "zh-TW": "zh-Hant", "es-MX": "es-419"};
// Name of a language in the language of the page.
export const langName = code => {
  const n = new Intl.DisplayNames(T.locale, {type: "language"}).of(LANG_CODE[code] || code);
  return n[0].toLocaleUpperCase(T.locale) + n.slice(1);
};

const missing = new Set(); // Pictures that did not load, so they are not asked for again on every change.
export function art(g) {
  const src =
    g.store === "steam"
      ? g.art || `https://shared.steamstatic.com/store_item_assets/steam/apps/${g.appid}/header.jpg`
      : !g.art || g.store !== "epic"
        ? g.art
        : g.art + "?h=270&w=480&resize=1";
  if (!src || missing.has(src)) return el("div", {className: "art"});
  return el("img", {
    className: "art",
    loading: "lazy",
    alt: "",
    draggable: false,
    src,
    onerror: e => {
      missing.add(src);
      e.target.replaceWith(el("div", {className: "art"}));
    },
  });
}

// `now` null = the length is unknown, so the bar only moves.
export function progress(label, now, text, thin) {
  const fill = el("i", now == null ? {} : {style: `width:${now}%`});
  const track = el("i", {className: now == null ? "moving" : "", role: "progressbar", "aria-label": label}, fill);
  if (now != null) track.setAttribute("aria-valuenow", Math.floor(now));
  return el("div", {className: thin ? "dl" : "dl full"}, track, text && el("span", {}, text));
}

// State of a download in one line: percent, speed, time left.
export function dlText(key) {
  const d = S.downloads[key],
    p = Math.floor(Math.min(100, d.percent || 0));
  if (d.stopped) return T.dlStopped(p);
  if (!d.done && d.by === "epic") return T.dlClient(T.app.epic);
  return !d.total || !d.done
    ? T.dlPreparing
    : [
        `${p}%`,
        T.dlOf(gb(d.done), gb(d.total)),
        d.speed && T.dlSpeed(Math.round(d.speed / 1e6)),
        d.eta && T.dlLeft(time(d.eta)),
      ]
        .filter(Boolean)
        .join(", ");
}

// Progress of a download on its card and on the game's page.
export function download(key, thin) {
  return progress(T.loading, Math.min(100, S.downloads[key].percent || 0), !thin && dlText(key), thin);
}

// Progress of an extra launcher that is being downloaded or installed.
export function componentBar() {
  const c = S.component,
    mb = n => Math.round(n / 1e6),
    p = c.total ? (100 * c.done) / c.total : 0;
  // The vendor's installer does not report its progress, so its bar only moves.
  return c.stage === "install"
    ? progress(T.needs, null, T.appInstalling(T.app[c.app]))
    : progress(T.needs, p, T.appLoading(T.app[c.app], Math.floor(p), mb(c.done), mb(c.total)));
}
