// The menu of one game on the right.
import {el} from "./dom.js";
import {S, T, act, call, details, redraw, ui} from "./state.js";
import {
  art,
  componentBar,
  day,
  download,
  gb,
  isRunning,
  lastPlayed,
  loading,
  marks,
  progress,
  removing,
  ring,
  shortName,
  time,
  translator,
} from "./format.js";
import {confirm} from "./confirm.js";
import {icon} from "./icons.js";
import {fade, glide} from "./motion.js";
import {tip} from "./tip.js";
import {tune} from "./tune.js";

export async function show(key) {
  const was = ui.open;
  if (was === key) return close();
  ui.open = key;
  const d = await details(key);
  if (ui.open !== key) return; // Another card was pressed meanwhile.
  ui.detail = d;
  const panel = document.getElementById("panel");
  if (document.body.classList.contains("panel-open")) redraw();
  else
    glide(() => {
      document.body.classList.add("panel-open");
      redraw();
    }, key);
  panel.scrollTop = 0;
  if (was) fade(panel.firstElementChild);
  if (!d.installed && !(key in ui.sizes)) measure(key);
}

// The store is asked after the page is there: its answer can take a few seconds. An unknown size is asked for again next time.
async function measure(key) {
  ui.sizes[key] = "wait";
  try {
    ui.sizes[key] = await call("size?key=" + encodeURIComponent(key));
  } catch {
    ui.sizes[key] = null;
  }
  redraw();
  if (!ui.sizes[key]) setTimeout(() => delete ui.sizes[key], 0);
}

// Before installation: how much space the game takes, and whether there is enough.
function need(d) {
  const s = ui.sizes[d.key];
  if (d.installed || S.downloads[d.key]) return null;
  if (s === "wait") return el("p", {className: "soft"}, T.sizeWait);
  if (!s) return el("p", {className: "soft"}, T.sizeUnknown);
  return [
    el(
      "p",
      {},
      (s.most ? T.sizeMost : T.sizeNeeds)(gb(s.disk)),
      s.download && s.download < s.disk * 0.97 && el("span", {className: "soft"}, " " + T.sizeLoads(gb(s.download))),
    ),
    s.disk > S.disk.free && el("p", {className: "bad"}, T.sizeShort(gb(S.disk.free))),
  ];
}

// A big Windows game on a Mac with little memory. The limits are McGames' own: games were tested with 16 GB only.
function memory(d) {
  const size = d.installed?.size || ui.sizes[d.key]?.disk || 0;
  return S.ram_gb < 16 && size > 2e10 && el("p", {className: "issues"}, T.ramLow(S.ram_gb));
}

// The content stays until the menu has slid away.
export function close() {
  const key = ui.open;
  if (!key) return;
  ui.open = null;
  glide(() => {
    document.body.classList.remove("panel-open");
    redraw();
  }, key);
  setTimeout(() => {
    if (!ui.open) {
      ui.detail = null;
      redraw();
    }
  }, 300);
}

// Settings of a session in words: level, resolution, FPS limit.
const setupName = r =>
  [
    r.level && (T.level[r.level] || T.customLevel),
    r.resolution,
    r.fps_cap ? T.fpsLimit(r.fps_cap) : T.noLimit,
    r.translator && translator(r.translator),
  ]
    .filter(Boolean)
    .join(", ");

function report(r) {
  const head = [
    r.chip.replace("BASE", "").trim(),
    r.ram,
    r.backend && translator({DXVK: "dxvk", DXMT: "dxmt", D3D_METAL: "d3dMetal"}[r.backend]),
    r.graphics && T.level[{ULTRA: "high"}[r.graphics] || r.graphics.toLowerCase()],
    r.resolution,
    r.fps && `${r.fps} FPS`,
    r.minutes && `${r.minutes} ${T.min}`,
  ]
    .filter(Boolean)
    .join(", ");
  return el(
    "li",
    {},
    el("b", {}, T.players_rating[r.rating]),
    `: ${head}`,
    r.note && el("div", {className: "soft", lang: "en"}, r.note),
  );
}

// A Mac game needs no translators or Windows ratings, so its page shows Mac facts only.
function macPart(d) {
  const f = d.facts,
    yes = x => x === "true";
  const arch = yes(f.arch.mac_arm) ? T.arm : yes(f.arch.mac64) ? T.intel : yes(f.arch.mac32) ? T.bit32 : T.archUnknown;
  const wiki = T.rating[f.native] || T.rating[f.rosetta];
  return [el("h3", {}, T.macTitle), el("p", {}, arch), wiki && el("p", {}, `${T.macRating}: ${wiki}.`)];
}

// Apple's toolkit: the person downloads it on Apple's page, McGames finds the file and installs it.
function toolkit() {
  const j = S.toolkit;
  if (j && j.stage !== "failed")
    return [
      progress(T.gptk, null, T.gptkStage[j.stage]),
      j.stage === "wait" &&
        el("p", {}, el("a", {href: S.toolkit_links.search, target: "_blank"}, T.gptkSearch), " ", T.gptkFind),
      j.stage !== "install" && el("button", {onclick: act("toolkit_cancel")}, T.cancel),
    ];
  return [
    j && el("p", {className: "bad"}, T.error[j.error] || T.error.failed),
    el("p", {className: "soft"}, T.gptkHow),
    el("button", {className: "main", onclick: act("toolkit")}, T.gptkGet),
  ];
}

// Extra launchers and Apple's toolkit. One button installs every missing launcher.
function needs(d) {
  const list = Object.entries(d.apps),
    missing = list.filter(x => !x[1]).map(x => x[0]),
    todo = d.profile.todo;
  const must = todo.includes("gptk"),
    gptk = must || todo.includes("gptk_optional"),
    c = S.component;
  if (!list.length && !gptk && !d.setup.length) return [];
  return [
    el("h3", {}, T.needs),
    gptk && el("div", {}, el("p", {}, must ? T.gptk : T.gptkBetter), toolkit()),
    el(
      "ul",
      {},
      list.map(([id, have]) => el("li", {}, have ? T.appReady(T.app[id]) : T.appMissing(T.app[id]))),
      d.setup.map(([id, done]) =>
        el("li", {}, T.setup[id] + ": " + (done ? T.setupDone : id === "epic_account" ? T.setupSignIn : T.setupLater)),
      ),
    ),
    c && c.stage !== "failed"
      ? componentBar()
      : missing.length > 0 &&
        el(
          "div",
          {},
          c && el("p", {className: "bad"}, T.appFailed(T.app[c.app])),
          el(
            "button",
            {className: "main", onclick: act("install_components", {key: d.key})},
            T.appInstall(missing.length),
          ),
        ),
  ];
}

// How a Windows game runs here, and what the wikis say.
function windowsPart(d) {
  const pr = d.profile,
    f = d.facts;
  const seen = [
    ["Whisky", f.whisky],
    ["Wine", f.wine],
    ["CrossOver", f.crossover],
    ["Bridgeplay", f.bridgeplay],
    ["Highball", f.highball?.value],
  ].filter(x => T.rating[x[1]]);
  return [
    el("h3", {}, T.how),
    el(
      "ul",
      {},
      pr.reasons.map(r => el("li", {}, T.reason[r])),
      pr.bits32 && el("li", {}, T.bits32),
    ),
    seen.length > 0 && el("h3", {}, T.wikis),
    seen.length > 0 && el("p", {}, seen.map(([k, v]) => `${k}: ${T.rating[v]}`).join(", ") + "."),
    [f.highball?.note, f.agw_notes]
      .filter(Boolean)
      .map(t =>
        el("p", {className: "soft", lang: "en"}, t.length > 420 ? t.slice(0, 420).replace(/\s\S*$/, "...") : t),
      ),
    f.odds && el("p", {className: "soft"}, T.odds(f.odds.tier, f.odds.n)),
  ];
}

// Removal of a game, after a question.
async function uninstall(d) {
  const steam = d.store === "steam";
  if (await confirm(T.uninstallAsk(d.name), T.uninstallNote(gb(d.installed.size), d.store), T.uninstall))
    await act("uninstall", {key: d.key}, () => (steam ? T.uninstallSteam : T.uninstalled(shortName(d.key))))();
}

// Space that an installed game takes, its folder in Finder, removal.
function files(d) {
  const mine = isRunning(d),
    gone = removing(d.key);
  return el(
    "div",
    {className: "row"},
    d.installed.size > 0 && el("span", {}, T.takes(gb(d.installed.size))),
    el("button", {onclick: act("files", {key: d.key})}, T.openFiles),
    el(
      "button",
      {
        className: "danger",
        disabled: mine || !!gone || Object.values(S.removing).includes("works"),
        title: mine ? T.error.game_is_running : "",
        onclick: () => uninstall(d),
      },
      gone ? [ring(null, S.removing[d.key]), gone] : T.uninstall,
    ),
  );
}

// The mark goes to every store where the person owns the game; the note says to which.
function star(d) {
  const told = when => {
    const names = x =>
      Object.keys(when)
        .filter(s => when[s] === x)
        .map(s => T.storeNames[s]);
    return [
      (d.favorite ? T.favoriteOff : T.favoriteOn)([...names("now"), ...names("later")]),
      names("later").length && T.favoriteLater,
      names("none").length && T.favoriteNone(names("none")),
    ]
      .filter(Boolean)
      .join(" ");
  };
  const words = d.favorite ? T.favoriteRemove : T.favoriteAdd;
  return el(
    "button",
    {
      className: "star",
      "aria-pressed": !!d.favorite,
      "aria-label": words,
      title: words,
      onclick: act("favorite", {key: d.key, on: !d.favorite}, told),
    },
    icon("favorite"),
  );
}

// The big button of a game: Install, Play, Stop, Resume.
function mainButton(d, busy) {
  const ready = d.installed?.ready,
    pr = d.profile;
  if (S.running_games.includes(d.key))
    return el("button", {onclick: act("stop", {key: d.key}, () => T.stopping)}, T.stopGame);
  if (d.installed)
    return el(
      "button",
      {
        className: "main",
        disabled: !ready || !!S.starting || !!S.removing[d.key],
        onclick: act("launch", {key: d.key, replace: !!busy}, () => T.starting(d.name)),
      },
      S.starting === d.key
        ? [ring(), T.isStarting]
        : !ready
          ? T.stillLoading
          : busy
            ? T.replaceGame(shortName(busy))
            : T.play,
    );
  return el(
    "button",
    {
      className: "main",
      onclick: act("install", {key: d.key}, () =>
        d.store !== "steam" ? T.backInstall : pr.branch ? T.branchInstall : T.steamInstall,
      ),
    },
    S.downloads[d.key] ? T.dlResume : pr.where === "windows" ? T.install : T.installMac,
  );
}

// The side page of one game, from its picture to its history.
export function panel() {
  const d = ui.detail;
  if (!d) return null;
  const busy = S.starting || S.running_games[0];
  const pr = d.profile,
    f = d.facts,
    win = pr.where === "windows",
    ready = d.installed?.ready;
  const wiki = (name, host, page) =>
    page &&
    el(
      "a",
      {href: `https://www.${host}/wiki/${encodeURIComponent(page.replaceAll(" ", "_"))}`, target: "_blank"},
      name,
    );
  const links = [
    f.steam &&
      f.players.length > 0 &&
      el("a", {href: "https://macgamingdb.app/games/" + f.steam, target: "_blank"}, "MacGamingDB"),
    f.highball && el("a", {href: f.highball.url, target: "_blank"}, "Highball"),
    f.odds && f.steam && el("a", {href: "https://www.protondb.com/app/" + f.steam, target: "_blank"}, "ProtonDB"),
    wiki("PCGamingWiki", "pcgamingwiki.com", f.pages.pcgw),
    wiki("AppleGamingWiki", "applegamingwiki.com", f.pages.agw),
  ].filter(Boolean);
  const basis = Object.entries(pr.basis)
    .map(([k, n]) => T.basis[k](n))
    .join(", ");
  return el(
    "div",
    {key: d.key},
    el("button", {className: "x", "aria-label": T.close, onclick: close}, "×"),
    art(d),
    el("div", {className: "title"}, el("h2", {}, d.name), star(d)),
    el(
      "p",
      {className: "v " + pr.verdict},
      marks({key: d.key, marks: pr.marks}, true),
      T.verdict[pr.verdict] + (d.minutes >= 60 ? `, ${T.played(time(d.minutes * 60))}` : ""),
    ),
    d.played_at > 0 && el("p", {className: "soft"}, lastPlayed(d)),
    win &&
      f.hand &&
      el(
        "p",
        {},
        f.hand[S.lang] || f.hand.en,
        " ",
        f.hand.url && el("a", {href: f.hand.url, target: "_blank"}, T.more),
      ),
    win && pr.verdict === pr.auto && T.why[pr.verdict] && el("p", {className: "soft"}, T.why[pr.verdict]),
    el(
      "p",
      {},
      pr.score == null ? T.noScore : el("b", {}, T.score(pr.score)),
      basis && el("span", {className: "soft"}, ` (${basis})`),
    ),
    S.downloads[d.key] && download(d.key),
    !loading(d.key) && el("div", {className: "row"}, mainButton(d, busy)),
    need(d),
    win && memory(d),
    ready &&
      busy &&
      busy !== d.key &&
      el("p", {className: "soft"}, S.starting ? T.waitStart(shortName(busy)) : T.unsaved),
    d.suggestions.filter(s => s.status === "open").map(tip),
    win && needs(d),
    d.installed && files(d),
    tune(d),
    win ? windowsPart(d) : macPart(d),
    d.fps.length > 0 && el("h3", {}, T.fpsBySettings),
    d.fps.length > 0 &&
      el(
        "table",
        {},
        el(
          "tr",
          {},
          T.fpsCols.map(h => el("th", {}, h)),
        ),
        d.fps.map(r =>
          el(
            "tr",
            {},
            [setupName(r), r.fps_avg, r.fps_low, r.gpu == null ? "?" : r.gpu + "%"].map(v => el("td", {}, String(v))),
          ),
        ),
      ),
    d.sessions.length > 0 && el("h3", {}, T.sessions),
    d.sessions.length > 0 &&
      el(
        "table",
        {},
        el(
          "tr",
          {},
          T.cols.map(h => el("th", {}, h)),
        ),
        d.sessions
          .slice()
          .reverse()
          .map(s =>
            el(
              "tr",
              {},
              [day(s.start), time(s.seconds), T.fb[s.feedback?.rating] || ""].map(v => el("td", {}, String(v))),
            ),
          ),
      ),
    el("h3", {}, T.players),
    f.players.length ? el("ul", {}, f.players.map(report)) : el("p", {className: "soft"}, T.playersNone),
    links.length > 0 &&
      el(
        "p",
        {},
        links.flatMap((l, i) => (i ? [", ", l] : [l])),
      ),
  );
}
