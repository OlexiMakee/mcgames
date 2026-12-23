// The settings page.
import {I18N, STORES} from "./i18n.js";
import {el} from "./dom.js";
import {icon} from "./icons.js";
import {$, S, T, act, call, redraw, say, ui} from "./state.js";
import {componentBar, gb, langName, translator} from "./format.js";
import {setupBox} from "./setup.js";
import {confirm} from "./confirm.js";
import {clientButtons} from "./strip.js";

// Name and swatch: the side panel's color, then the page's.
const THEMES = {
  auto: "#f8fafc 50%,#000 50%",
  light: "#262626 50%,#f2f2f2 50%",
  "light-warm": "#3a2c1e 50%,#f4ecdc 50%",
  "light-cool": "#0f172a 50%,#f8fafc 50%",
  black: "#000,#000",
  "dark-warm": "#14100b 50%,#3d3226 50%",
  "dark-cool": "#0f172a 50%,#26324a 50%",
};
const h = text => el("h2", {}, text),
  box = (...content) => el("section", {className: "box"}, ...content),
  soft = text => el("p", {className: "soft"}, text);
const link = (href, name) => el("a", {href, target: "_blank"}, name);
// A setting that is on or off.
const check = (checked, change, name, more = {}) =>
  el(
    "label",
    more,
    el("input", {
      type: "checkbox",
      checked,
      disabled: !!more.off,
      onchange: e => act("config", change(e.target.checked))(),
    }),
    name,
  );
// A setting with one choice out of several.
const pick = (key, now, id, name, dot) =>
  el(
    "button",
    {className: id === "auto" ? "wide" : "", "aria-pressed": id === now, onclick: act("config", {[key]: id})},
    dot && el("i", {style: `background:linear-gradient(90deg,${dot})`}),
    name,
  );

// The tabs, each with its boxes. Boxes stand in one to three columns, as many as the window has room for.
const TABS = {
  general: () => [language(), themes()],
  games: () => [starts(), play()],
  sound: () => [output(), input()],
  controller: () => [controllers()],
  numbers: () => [numbers()],
  stores: () => stores(),
  system: () => [box(h(T.parts), setupBox()), data(), mac(), support(), leave()],
};

// The settings page: the row of tabs and the boxes of the open one.
export const settings = () => [
  el(
    "div",
    {key: "tabs", className: "tabs", role: "tablist", "aria-label": T.settings},
    Object.keys(TABS).map(id =>
      el("button", {key: id, role: "tab", "aria-selected": id === ui.tab, onclick: () => openTab(id)}, T.tabs[id]),
    ),
  ),
  el("div", {key: "boxes-" + ui.tab, className: "form boxes", role: "tabpanel"}, TABS[ui.tab]()),
];
function openTab(id) {
  ui.tab = id;
  say("");
  redraw();
}

// Language of the page.
const language = () =>
  box(
    h(T.appLanguage),
    el(
      "div",
      {className: "langs", role: "group", "aria-label": T.appLanguage},
      Object.entries(I18N).map(([id, x]) => pick("lang", S.lang, id, x.name)),
    ),
  );

// Colours, by day and by night.
const themes = () =>
  box(
    h(T.theme),
    el(
      "div",
      {className: "themes", role: "group", "aria-label": T.theme},
      Object.entries(THEMES).map(([id, dot]) => pick("theme", S.config.theme, id, T.themes[id], dot)),
    ),
    soft(T.themeNote(T.themes[S.config.theme_light], T.themes[S.config.theme_dark])),
  );

// Which numbers are shown over a game.
function numbers() {
  const c = S.config,
    items = Object.keys(T.overlay);
  return box(
    h(T.ovTitle),
    el("p", {}, T.ovKey),
    check(c.overlay, v => ({overlay: v}), T.ovShow),
    items.map(id =>
      check(
        c.overlay_items.includes(id),
        v => ({overlay_items: items.filter(k => (k === id ? v : c.overlay_items.includes(k)))}),
        T.overlay[id],
        {className: "sub", off: !c.overlay},
      ),
    ),
    soft(T.ovNote),
  );
}

// One device out of the connected ones, or the same as macOS. A chosen device that is away stays in the list.
function devices(kind) {
  const now = S.config["sound_" + kind],
    key = "sound_" + kind,
    list = S.sounds.filter(x => x[kind]),
    away = now && !list.some(x => x.id === now.id);
  return [
    el(
      "select",
      {"aria-label": T.sound[kind], onchange: e => act("config", {[key]: e.target.value || null}, () => T.saved)()},
      el("option", {value: "", selected: !now}, T.soundAuto(list.find(x => x["main_" + kind])?.name)),
      away && el("option", {value: now.id, selected: true, disabled: true}, T.soundAway(now.name)),
      list.map(x => el("option", {value: x.id, selected: now?.id === x.id}, x.name)),
    ),
    away && el("p", {className: "issues"}, T.soundMissing(now.name)),
  ];
}
// The chosen device if it is connected; without one the server takes the device of macOS.
const present = kind => S.sounds.find(x => x[kind] && x.id === S.config["sound_" + kind]?.id)?.id;

// Where games play their sound.
const output = () =>
  box(
    h(T.sound.output),
    devices("output"),
    el(
      "div",
      {className: "row"},
      el("button", {onclick: act("sound_test", {kind: "output", device: present("output")})}, T.soundPlay),
    ),
    soft(T.soundNote),
  );

// The microphone: which one, whether it hears, and what macOS answered.
const input = () =>
  box(
    h(T.mic),
    devices("input"),
    el("p", {}, T.micState[S.mic] || T.micState.ask),
    el(
      "div",
      {className: "row"},
      S.mic === "allowed" &&
        el(
          "button",
          {
            onclick: ev => {
              say(T.soundSpeak);
              act("sound_test", {kind: "input", device: present("input")}, T.soundLevel)(ev);
            },
          },
          T.soundListen,
        ),
      el("button", {onclick: act("mic_settings")}, T.micChange),
    ),
  );

// Connected controllers.
const controllers = () =>
  box(
    h(T.gamepad),
    S.gamepads.length
      ? el(
          "ul",
          {className: "parts"},
          S.gamepads.map(g =>
            el("li", {}, g.name, el("span", {className: "soft"}, g.cable ? T.padCable : T.padAir(g.battery))),
          ),
        )
      : el("p", {}, T.noGamepad),
    soft(T.padNote),
    soft(T.padHere),
  );

// What happens while a game runs and after it.
const play = () =>
  box(
    h(T.playing),
    check(S.config.keep_awake, v => ({keep_awake: v}), T.awake),
    check(S.config.ask_feedback, v => ({ask_feedback: v}), T.askSetting),
  );

// Language and monitor of games that have no choice of their own.
const starts = () =>
  box(
    h(T.changeStoreLang),
    el(
      "select",
      {
        "aria-label": T.changeStoreLang,
        disabled: !!S.busy.language,
        onchange: e =>
          act("config", {game_language: e.target.value}, () => (S.busy.language ? T.langApplying : T.saved))(),
      },
      S.main_languages.map(({id, code}) =>
        el("option", {value: id, selected: S.store_language === id}, langName(code)),
      ),
    ),
    soft(T.langDefaultNote),
    h(T.display),
    el(
      "select",
      {
        "aria-label": T.display,
        onchange: e => act("config", {display: e.target.value || null}, () => T.saved)(),
      },
      el("option", {value: "", selected: !S.config.display}, T.displayAuto),
      S.displays.map(x => el("option", {value: x.id, selected: S.config.display === x.id}, T.displayName(x))),
    ),
    soft(T.displayNote),
  );

// Sign-in with a code that the store shows in the browser.
const signIn = (ok, how, url, open, id, field, path, done) =>
  ok
    ? el("p", {}, T.epicOk)
    : el(
        "div",
        {},
        el("p", {}, how),
        el("div", {className: "row"}, link(url, open)),
        el(
          "div",
          {className: "row"},
          el("input", {id, placeholder: field, "aria-label": field, autocomplete: "off", size: 36}),
          el("button", {className: "main", onclick: ev => act(path, {code: $(id).value}, () => done)(ev)}, T.signIn),
        ),
      );

// Account of a store: Steam signs in inside its own window, the other two here.
const accounts = {
  steam: () =>
    S.steam_signed_in
      ? el("p", {}, T.epicOk)
      : el("button", {onclick: act("open_client", {id: "steam"}, () => T.steamOpening)}, T.steamSignIn),
  epic: () =>
    signIn(
      S.epic_signed_in,
      T.epicHow,
      "https://legendary.gl/epiclogin",
      T.epicOpen,
      "code",
      "authorizationCode",
      "epic_login",
      T.epicDone,
    ),
  gog: () => signIn(S.gog_signed_in, T.gogHow, S.gog_url, T.gogOpen, "gog-code", T.gogField, "gog_login", T.epicDone),
};

// Programs of one store. Windows ones can be added here; the Mac's own ones are only shown when they are there.
function programs(ids) {
  const have = id => S.clients.find(c => c.id === id),
    c = S.component;
  return [
    el(
      "ul",
      {className: "parts clients"},
      ids
        .filter(id => have(id) || !/^mac_|^steam$/.test(id))
        .map(id =>
          el(
            "li",
            {key: id},
            icon(id.replace("mac_", "")),
            el("span", {}, T.app[id]),
            have(id)
              ? clientButtons(have(id))
              : el("button", {disabled: !!c && c.stage !== "failed", onclick: act("install_client", {id})}, T.install),
          ),
        ),
    ),
    c &&
      ids.includes(c.app) &&
      (c.stage === "failed" ? el("p", {className: "bad"}, T.appFailed(T.app[c.app])) : componentBar()),
  ];
}

// Every store with its account and programs, then the launchers that only some games need.
function stores() {
  const of = store => S.all_clients.filter(id => id.replace("mac_", "") === store),
    others = S.all_clients.filter(id => !(id.replace("mac_", "") in accounts));
  return [
    ...Object.keys(accounts).map(store => box(h(STORES[store]), accounts[store](), programs(of(store)))),
    box(h(T.launchers), soft(T.clientsNote), programs(others)),
  ];
}

// Refresh of game data by hand, and which sources failed.
function data() {
  const failed = Object.keys(S.refresh.errors || {});
  return box(
    h(T.base),
    el("p", {}, T.baseNote),
    failed.length > 0 && el("p", {className: "issues"}, T.baseFailed(failed.join(", "))),
    el("button", {disabled: !!S.busy.refresh, onclick: act("refresh", {}, () => T.refreshStarted)}, T.refreshNow),
  );
}

// Facts about this Mac and the installed tools.
const mac = () =>
  box(
    h(T.mac),
    el("p", {}, T.macInfo(S.hardware)),
    el(
      "p",
      {},
      `${T.translators}: ` +
        Object.entries(S.hardware.backends)
          .map(([k, v]) => `${translator(k)} ${v ? T.yes : T.nope}`)
          .join(", ") +
        ".",
    ),
  );

// The program goes; what grew around it is asked about, and nothing is ticked beforehand.
const leave = () =>
  box(h(T.leave), soft(T.leaveNote), el("button", {className: "danger", onclick: askLeave}, T.leaveButton));
// Removal of McGames: what goes with it is counted and ticked here.
async function askLeave(ev) {
  const b = ev.currentTarget;
  b.disabled = true;
  say(T.leaveCount);
  let r;
  try {
    r = await call("removal");
    say("");
  } catch {
    return say(T.error.failed);
  } finally {
    b.disabled = false;
  }
  const boxes = Object.entries(r.parts).map(([id, size]) => [id, el("input", {type: "checkbox"}), size]);
  const text = [
    el("p", {}, T.leaveAsk),
    ...boxes.map(([id, box, size]) =>
      el(
        "label",
        {className: "part"},
        box,
        el("span", {}, T.leavePart[id], el("small", {}, `${gb(size)} ${T.gb}. ${T.leaveWhy[id]}`)),
      ),
    ),
    el("p", {}, T.leaveTrash),
  ];
  if (await confirm(T.leaveTitle, text, T.leaveYes)) {
    say(T.leaving);
    await act("remove", {parts: boxes.filter(x => x[1].checked).map(x => x[0])}, () => T.leaving)();
  }
}

// Links and wallets for those who want to support the project.
function support() {
  const d = S.support,
    copy = text => async () => {
      await navigator.clipboard.writeText(text);
      say(T.copied);
    };
  return box(
    h(T.support),
    el("p", {}, T.supportNote),
    el(
      "div",
      {className: "row"},
      d.repository && link(d.repository, T.repository),
      d.links.map(x => link(x.url, x.name)),
    ),
    d.wallets.map(x =>
      el(
        "div",
        {className: "wallet"},
        el("b", {}, x.name),
        el("code", {}, x.address),
        el("button", {onclick: copy(x.address)}, T.copy),
      ),
    ),
  );
}
