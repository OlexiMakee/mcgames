// The settings page.
import {I18N} from "./i18n.js";
import {el} from "./dom.js";
import {icon} from "./icons.js";
import {$, S, T, act, call, say} from "./state.js";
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

// The settings page, all sections in order.
export const settings = () =>
  el(
    "div",
    {key: "settings", className: "form"},
    looks(),
    numbers(),
    microphone(),
    storeLanguage(),
    accounts(),
    clients(),
    h(T.parts),
    setupBox(),
    data(),
    mac(),
    support(),
    leave(),
  );

// Language of the page and its colours, by day and by night.
const looks = () => [
  h(T.appLanguage),
  el(
    "div",
    {className: "langs", role: "group", "aria-label": T.appLanguage},
    Object.entries(I18N).map(([id, x]) => pick("lang", S.lang, id, x.name)),
  ),
  h(T.theme),
  el(
    "div",
    {className: "themes", role: "group", "aria-label": T.theme},
    Object.entries(THEMES).map(([id, dot]) => pick("theme", S.config.theme, id, T.themes[id], dot)),
  ),
  soft(T.themeNote(T.themes[S.config.theme_light], T.themes[S.config.theme_dark])),
];

// Which numbers are shown over a game, and whether a question comes after it.
function numbers() {
  const c = S.config,
    items = Object.keys(T.overlay);
  return [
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
    check(c.ask_feedback, v => ({ask_feedback: v}), T.askSetting),
  ];
}

// Microphone for voice chat: what macOS answered, and the way to change it.
const microphone = () => [
  h(T.mic),
  el("p", {}, T.micState[S.mic] || T.micState.ask),
  el("button", {onclick: act("mic_settings")}, T.micChange),
];

// Language in which games are installed.
const storeLanguage = () => [
  h(T.changeStoreLang),
  el(
    "select",
    {
      "aria-label": T.changeStoreLang,
      disabled: !!S.busy.language,
      onchange: e =>
        act("config", {game_language: e.target.value}, () => (S.busy.language ? T.langApplying : T.saved))(),
    },
    S.main_languages.map(({id, code}) => el("option", {value: id, selected: S.store_language === id}, langName(code))),
  ),
  soft(T.langDefaultNote),
];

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

// Accounts of Epic and GOG; Steam signs in inside its own window.
const accounts = () => [
  h("Epic"),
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
  h("GOG"),
  signIn(S.gog_signed_in, T.gogHow, S.gog_url, T.gogOpen, "gog-code", T.gogField, "gog_login", T.epicDone),
];

// Windows programs can be added here; the Mac's own ones are only shown when they are there.
function clients() {
  const have = id => S.clients.find(c => c.id === id),
    c = S.component;
  return [
    h(T.clients),
    soft(T.clientsNote),
    el(
      "ul",
      {className: "parts clients"},
      S.all_clients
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
    c && (c.stage === "failed" ? el("p", {className: "bad"}, T.appFailed(T.app[c.app])) : componentBar()),
  ];
}

// Refresh of game data by hand, and which sources failed.
function data() {
  const failed = Object.keys(S.refresh.errors || {});
  return [
    h(T.base),
    el("p", {}, T.baseNote),
    failed.length > 0 && el("p", {className: "issues"}, T.baseFailed(failed.join(", "))),
    el("button", {disabled: !!S.busy.refresh, onclick: act("refresh", {}, () => T.refreshStarted)}, T.refreshNow),
  ];
}

// Facts about this Mac and the installed tools.
const mac = () => [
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
];

// The program goes; what grew around it is asked about, and nothing is ticked beforehand.
const leave = () => [
  h(T.leave),
  soft(T.leaveNote),
  el("button", {className: "danger", onclick: askLeave}, T.leaveButton),
];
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
  return [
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
  ];
}
