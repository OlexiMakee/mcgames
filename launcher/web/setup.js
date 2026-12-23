// The common parts: Whisky, Wine, DXMT, Steam. Shown over the library until everything is there, later in the settings.
import {el} from "./dom.js";
import {S, T, act} from "./state.js";
import {progress} from "./format.js";
import {open} from "./side.js";

export const setupLeft = () => S.setup.filter(x => !x[1]).length;

// Progress of the installation of the parts.
function bar(j) {
  const mb = n => Math.round(n / 1e6);
  return progress(
    T.parts,
    j.total ? (100 * j.done) / j.total : null,
    (T.part[j.step] || T.partsStart) + (j.total ? `: ${mb(j.done)} / ${mb(j.total)} MB` : ""),
  );
}

// List of the parts that Windows games need, which are ready, and the button to install the rest.
export function setupBox() {
  const j = S.setup_job,
    failed = j?.failed || {},
    left = setupLeft();
  return [
    el(
      "ul",
      {className: "parts"},
      S.setup.map(([id, ok]) =>
        el(
          "li",
          {},
          T.part[id],
          el("span", {className: failed[id] ? "bad" : "soft"}, failed[id] || (ok ? T.setupDone : T.nope)),
        ),
      ),
    ),
    j && !j.failed
      ? bar(j)
      : left > 0 &&
        el(
          "button",
          {className: "main", onclick: act("setup", {}, () => T.partsStart)},
          left === S.setup.length ? T.partsInstall : T.partsRepair,
        ),
    left > 0 && el("p", {className: "soft"}, T.partsNote),
  ];
}

// First start: parts, then the two accounts.
export function guide() {
  const steam = S.setup.find(x => x[0] === "steam")[1];
  if (!setupLeft() && (S.steam_signed_in || S.epic_signed_in || S.games.length)) return null;
  return el(
    "div",
    {key: "guide", className: "form guide"},
    el("h2", {}, T.guide),
    setupBox(),
    steam &&
      el(
        "div",
        {className: "row"},
        el(
          "button",
          {disabled: S.steam_signed_in, onclick: act("open_client", {id: "steam"}, () => T.steamOpening)},
          S.steam_signed_in ? T.steamOk : T.steamSignIn,
        ),
        el("button", {onclick: () => open("settings")}, T.epicSignIn),
        el("button", {onclick: () => open("settings")}, T.gogSignIn),
        el("button", {onclick: act("refresh", {}, () => T.refreshStarted)}, T.refreshNow),
      ),
  );
}
