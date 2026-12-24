// The settings of one game, folded on its page until they are needed.
import {el} from "./dom.js";
import {icon} from "./icons.js";
import {S, T, act, flip} from "./state.js";
import {langName, translator} from "./format.js";

// Choice of the language of one game.
function gameLanguage(d) {
  const l = d.language;
  return [
    el("h3", {}, T.changeLang),
    el(
      "select",
      {
        "aria-label": T.changeLang,
        disabled: !!S.busy.language,
        onchange: e =>
          act("language", {key: d.key, language: e.target.value}, () => (S.busy.language ? T.langApplying : T.saved))(),
      },
      l.options.map(x =>
        el("option", {value: x.id, selected: l.now === x.id}, langName(x.code) + (x.audio ? T.voiced : "")),
      ),
    ),
    !l.known && el("p", {className: "soft"}, T.langUnknown),
  ];
}

// Where a Windows game opens. The game of a Mac program decides that itself, and macOS lets nobody else.
function monitor(d) {
  const common = S.displays.find(x => x.id === S.config.display),
    away = d.display && !S.displays.some(x => x.id === d.display);
  if (d.profile.where !== "windows") return [el("h3", {}, T.display), el("p", {className: "soft"}, T.displayMac)];
  return [
    el("h3", {}, T.display),
    el(
      "select",
      {
        "aria-label": T.display,
        onchange: e => act("display", {key: d.key, display: e.target.value || null}, () => T.saved)(),
      },
      el("option", {value: "", selected: !d.display}, T.displayCommon(common && T.displayName(common))),
      away && el("option", {value: d.display, selected: true, disabled: true}, T.displayAway),
      S.displays.map(x =>
        el(
          "option",
          {value: x.id, selected: d.display === x.id},
          T.displayName(x) + (x.main ? ` (${T.displayMain})` : ""),
        ),
      ),
    ),
  ];
}

// Sound devices of this game. Empty = the common choice from the settings.
function sound(d) {
  const row = kind => {
    const own = d.sound[kind],
      common = S.config["sound_" + kind],
      list = S.sounds.filter(x => x[kind]),
      away = own?.id && !list.some(x => x.id === own.id);
    return el(
      "select",
      {
        "aria-label": T.sound[kind],
        onchange: e => act("sound", {key: d.key, kind, device: e.target.value || null}, () => T.applied)(),
      },
      el("option", {value: "", selected: !own}, `${T.soundShort[kind]}: ${T.soundCommon(common?.name)}`),
      el("option", {value: "auto", selected: own === "auto"}, T.soundAuto()),
      away && el("option", {value: own.id, selected: true, disabled: true}, T.soundAway(own.name)),
      list.map(x => el("option", {value: x.id, selected: own?.id === x.id}, x.name)),
    );
  };
  return [el("h3", {}, T.tabs.sound), el("div", {className: "pair"}, row("output"), row("input"))];
}

// The DirectX translator and the game's own graphics level.
function drawing(d) {
  const pr = d.profile,
    g = d.graphics,
    own = pr.reasons.includes("user_choice");
  return [
    g && el("h3", {}, T.graphics),
    g &&
      el(
        "select",
        {
          "aria-label": T.graphics,
          onchange: e => act("level", {key: d.key, level: e.target.value || null}, () => T.saved)(),
        },
        el("option", {value: ""}, T.recommended(T.level[g.recommended], g.source)),
        Object.entries(T.level).map(([k, name]) => el("option", {value: k, selected: g.level === k}, name)),
      ),
    g && el("p", {className: "soft"}, T.graphicsNote),
    el("h3", {}, T.translator),
    pr.locked
      ? el("p", {}, translator(pr.settings.graphicsBackend))
      : el(
          "select",
          {
            "aria-label": T.translator,
            onchange: e => act("profile", {key: d.key, graphicsBackend: e.target.value || null}, () => T.saved)(),
          },
          el("option", {value: ""}, T.recommended(translator(pr.recommended.backend), pr.recommended.source)),
          Object.entries(S.hardware.backends)
            .filter(x => x[1] && !(pr.bits32 && x[0] === "d3dMetal"))
            .map(([k]) => el("option", {value: k, selected: own && pr.settings.graphicsBackend === k}, translator(k))),
        ),
  ];
}

const vibration = d => [
  el("h3", {}, d.vibration_in_settings ? T.vibrationWireless : T.vibration),
  el("p", {}, d.vibration_in_settings ? T.vibrationWirelessNote : T.vibrationNote),
  el(
    "button",
    {
      disabled: !!S.running,
      onclick: act("vibration", {key: d.key, on: !d.vibration}, () =>
        d.vibration_in_settings ? T.saved : d.vibration ? T.vibOff : T.vibOn,
      ),
    },
    d.vibration ? T.off : T.on,
  ),
];

const overlay = d =>
  el(
    "label",
    {},
    el("input", {
      type: "checkbox",
      checked: d.overlay,
      onchange: e => act("overlay", {key: d.key, on: e.target.checked})(),
    }),
    T.ovGame,
  );

// The player may disagree with the rules; "automatic" gives the choice back to them.
function category(d) {
  const pr = d.profile,
    mine = pr.verdict !== pr.auto || d.category;
  return [
    el("h3", {}, T.category),
    el(
      "select",
      {
        "aria-label": T.category,
        onchange: e => act("category", {key: d.key, category: e.target.value || null}, () => T.saved)(),
      },
      el("option", {value: ""}, T.autoCategory(T.verdict[pr.auto])),
      Object.keys(T.windowsViews).map(k =>
        el("option", {value: k, selected: !!mine && pr.verdict === k}, T.verdict[k]),
      ),
    ),
  ];
}

// One line until it is opened; what is inside is told next to it. Open or folded for every game alike.
export function tune(d) {
  const win = d.profile.where === "windows",
    open = !!S.game_settings;
  return el(
    "div",
    {key: "tune", className: open ? "fold open" : "fold"},
    el(
      "button",
      {"aria-expanded": open, onclick: () => flip("game_settings")},
      el("span", {}, el("b", {}, T.tune), el("small", {}, win ? T.tuneWindows : T.tuneMac)),
      icon(open ? "up" : "down"),
    ),
    el(
      "div",
      {className: "more"},
      el(
        "div",
        {},
        monitor(d),
        gameLanguage(d),
        win && S.sounds.length > 0 && sound(d),
        win && drawing(d),
        d.vibration != null && vibration(d),
        overlay(d),
        win && category(d),
      ),
    ),
  );
}
