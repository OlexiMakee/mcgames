"use strict";
const token = location.hash.slice(1);
const $ = id => document.getElementById(id);
let T = I18N.en, S = null, answer = null, view = "installed", open = null, detail = null, stamp = "";

const call = async (path, body) => {
  const r = await fetch("/api/" + path, {method: body ? "POST" : "GET", headers: {"X-Token": token}, body: body && JSON.stringify(body)});
  const j = await r.json();
  if (!r.ok) throw Object.assign(new Error(j.error), {code: j.error});
  return j;
};
// All page content goes through text nodes: names and notes come from the web.
const el = (tag, props = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k.startsWith("aria") ? e.setAttribute(k, v) : (e[k] = v);
  e.append(...kids.flat(9).filter(x => x != null && x !== false));
  return e;
};
// Plain line drawings on a 24 px grid.
const ICONS = {installed: "M12 3v12m-5-5 5 5 5-5M4 20h16", favorite: "m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.600l6.200-.9z",
  all: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z", native: "M5 5h14v10H5zM2 19h20", good: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M8 12l3 3 5-6",
  issues: "M12 4 2.500 20h19zM12 10v4m0 3v.01", bad: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M9 9l6 6m0-6-6 6", unknown: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M9.500 9.500a2.500 2.500 0 1 1 2.500 3v1m0 3v.01",
  tips: "M9 18h6m-5 3h4M12 3a6 6 0 0 0-3.500 10.900V15h7v-1.100A6 6 0 0 0 12 3", settings: "M4 7h9m4 0h3M4 17h3m4 0h9M13 5v4h4V5zM7 15v4h4v-4z"};
function icon(name) {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"), p = document.createElementNS(s.namespaceURI, "path");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("class", "icon"); s.setAttribute("aria-hidden", "true"); p.setAttribute("d", ICONS[name]);
  s.append(p);
  return s;
}
const say = text => { $("note").textContent = text; $("note").hidden = !text; };
const act = (path, body, done) => async ev => {
  const b = ev?.currentTarget;
  if (b) b.disabled = true;
  try { await call(path, body || {}); await load(); say((typeof done === "function" ? done() : done) || ""); }
  catch (e) { say(T.error[e.code] || T.error.failed); }
  finally { if (b) b.disabled = false; }
};
const time = s => s < 60 ? `${s} ${T.sec}` : s < 3600 ? `${Math.round(s / 60)} ${T.min}` : `${(s / 3600).toLocaleString(T.locale, {maximumFractionDigits: 1})} ${T.hour}`;
const day = t => new Date(t * 1000).toLocaleString(T.locale, {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"});
const B = n => BACKENDS[n] || T.standard;

const VIEWS = {
  favorite: g => g.favorite, installed: g => !!g.installed || !!loading(g.key), all: () => true,
  ...Object.fromEntries(["native", "good", "unknown", "bad"].map(v => [v, g => g.verdict === v])),
  issues: g => g.verdict === "issues" || g.verdict === "setup",
};
// The score says how well a Windows game runs here, so Mac games go after them.
const points = g => g.where === "windows" ? g.score ?? -1 : -2;
const SORT = {hours: (a, b) => b.minutes - a.minutes, name: () => 0, score: (a, b) => points(b) - points(a) || b.minutes - a.minutes};
const isRunning = g => S.running_games.includes(g.key) || S.starting === g.key;
const nameOf = key => S.games.find(g => g.key === key)?.name || key;

const loading = key => S.downloads[key] && !S.downloads[key].stopped;
const gb = n => (n / 1e9).toLocaleString(T.locale, {maximumFractionDigits: 1});

// `full` = the game page, otherwise the thin bar of a card. Polling swaps these nodes without redrawing the page.
function bar(key, full) {
  const d = S.downloads[key], p = Math.min(100, d?.percent || 0), box = el("div", {className: full ? "dl full" : "dl"});
  box.dataset.key = key;
  if (!d) return box;
  const track = el("i", {role: "progressbar"}, el("i"));
  track.setAttribute("aria-valuenow", Math.floor(p));
  track.setAttribute("aria-label", T.loading);
  track.firstChild.style.width = p + "%";
  box.append(track);
  if (full) box.append(el("span", {}, d.stopped ? T.dlStopped(Math.floor(p)) : !d.total || !d.done ? T.dlPreparing
    : [`${Math.floor(p)}%`, T.dlOf(gb(d.done), gb(d.total)), d.speed && T.dlSpeed(Math.round(d.speed / 1e6)), d.eta && T.dlLeft(time(d.eta))].filter(Boolean).join(", ")));
  return box;
}
const bars = () => document.querySelectorAll(".dl[data-key]").forEach(x => x.replaceWith(bar(x.dataset.key, x.classList.contains("full"))));

const shortName = key => nameOf(key).split(/: | [—–-] /)[0];

function art(g) {
  const src = g.store === "steam" ? `https://shared.steamstatic.com/store_item_assets/steam/apps/${g.appid}/header.jpg`
    : g.art ? g.art + "?h=270&w=480&resize=1" : "";
  if (!src) return el("div", {className: "art"});
  const i = el("img", {className: "art", loading: "lazy", alt: ""});
  i.onerror = () => i.replaceWith(el("div", {className: "art"}));
  i.src = src;
  return i;
}

function side() {
  const item = (id, name, n) => el("button", {onclick: () => { view = id; $("q").value = ""; say(""); render(); }, "aria-current": view === id}, icon(id), name, el("span", {}, n == null ? "" : String(n)));
  const group = names => Object.entries(names).map(([id, name]) => item(id, name, S.games.filter(VIEWS[id]).length));
  if (view === "tips" && !S.suggestions.length) view = "installed";
  $("side").replaceChildren(
    el("div", {id: "brand"}, "Mc'Games"),
    ...group(T.views), el("h2", {}, T.windowsGames), ...group(T.windowsViews),
    S.suggestions.length ? el("div", {className: "gap"}, item("tips", T.tips, S.suggestions.length)) : "",
    el("div", {className: "foot"}, machine(),
      el("p", {}, S.busy.refresh ? T.refreshing : S.refreshed ? T.refreshed(day(S.refreshed)) : T.noBase),
      el("div", {className: "pair"}, item("settings", T.settings), killAll())));
}

// Asks by turning into its own confirmation for five seconds: it closes games without saving.
let sure = 0;
function killAll() {
  const b = el("button", {className: "kill", title: T.killNote});
  const draw = () => { const on = Date.now() < sure; b.textContent = on ? T.killSure : T.kill; b.classList.toggle("on", on); };
  b.onclick = async () => {
    if (Date.now() >= sure) { sure = Date.now() + 5000; say(T.killNote); draw(); setTimeout(() => { if (b.isConnected) draw(); }, 5100); return; }
    sure = 0; b.disabled = true;
    try { const r = await call("kill_all", {}); await load(); say(T.killed(r.result)); } catch (e) { say(T.error[e.code] || T.error.failed); }
    finally { b.disabled = false; draw(); }
  };
  draw();
  return b;
}

// Polling swaps only this block, so the menu keeps its focus.
function machine() {
  const hw = S.hardware, d = S.disk, used = 100 * (1 - d.free / d.total), track = el("i", {}, el("i")), big = n => Math.round(n / 1e9);
  track.firstChild.style.width = used + "%";
  const part = (name, lines) => [el("dt", {}, name), ...lines.map(x => el("dd", {}, x))];
  return el("dl", {id: "machine"},
    part(T.mac, [hw.chip, T.cores(hw.cpu_cores[0] + hw.cpu_cores[1], hw.gpu_cores), `${hw.ram_gb} ${T.gb} RAM, macOS ${hw.macos}`]),
    part(T.monitors, S.displays.map(T.displayName)),
    part(T.gamepads, S.gamepads.length ? S.gamepads.map(g => `${g.name}, ${g.cable ? T.cable : "Bluetooth"}`) : [T.noGamepads]),
    part(T.disk, [T.free(big(d.free), big(d.total))]), el("dd", {className: d.free < 5e10 ? "meter low" : "meter"}, track));
}

function tip(s, withName) {
  const ch = s.change, name = ch?.graphicsBackend && B(ch.graphicsBackend), level = ch?.level && T.level[ch.level];
  return el("div", {className: "tip"}, withName && el("b", {}, nameOf(s.key)), el("p", {}, T.tip[s.code](s.facts, name, level)),
    el("div", {className: "row"},
      ch && el("button", {className: "main", onclick: act("suggestion", {id: s.id, accept: true}, () => T.applied)}, ch.rollback ? T.rollback : T.apply),
      el("button", {onclick: act("suggestion", {id: s.id, accept: false})}, ch ? T.no : T.ok)));
}

// Asked once after the game closes; the second step appears only when something was wrong.
function ask() {
  const a = S.ask, box = $("ask");
  box.hidden = !a;
  if (!a) { answer = null; return; }
  if (answer?.session !== a.session) answer = {session: a.session, rating: a.early ? "bad" : null, problems: new Set(a.early ? ["crash"] : [])};
  const send = rating => act("feedback", {session: a.session, rating, problems: [...answer.problems]}, () => rating && T.thanks);
  box.replaceChildren(el("b", {}, T.ask(nameOf(a.key))), el("p", {className: "soft"}, T.askNote),
    el("div", {className: "row"}, Object.entries(T.ans).map(([id, name]) => el("button", {"aria-pressed": answer.rating === id,
      onclick: ev => { if (id === "good") { answer.problems.clear(); return send("good")(ev); } answer.rating = id; ask(); }}, name)),
      el("button", {className: "plain", onclick: act("feedback", {session: a.session, rating: null})}, T.skip)),
    ...(answer.rating ? [el("p", {}, T.whatWrong),
      el("div", {className: "row"}, Object.entries(T.problem).map(([id, name]) => el("button", {"aria-pressed": answer.problems.has(id),
        onclick: () => { answer.problems.has(id) ? answer.problems.delete(id) : answer.problems.add(id); ask(); }}, name))),
      el("div", {className: "row"}, el("button", {className: "main", onclick: send(answer.rating)}, T.send))] : []));
}

// Name and swatch: the side panel's color, then the page's.
const THEMES = {auto: "#f8fafc 50%,#000 50%", light: "#262626 50%,#f2f2f2 50%", "light-warm": "#3a2c1e 50%,#f4ecdc 50%", "light-cool": "#0f172a 50%,#f8fafc 50%",
  black: "#000,#000", "dark-warm": "#14100b 50%,#3d3226 50%", "dark-cool": "#0f172a 50%,#26324a 50%"};
const night = matchMedia("(prefers-color-scheme: dark)");
night.onchange = () => S && language();
function settings() {
  const c = S.config, hw = S.hardware, code = el("input", {placeholder: "authorizationCode", autocomplete: "off", size: 36});
  const check = (key, text) => el("label", {}, el("input", {type: "checkbox", checked: c[key], onchange: e => act("config", {[key]: e.target.checked})()}), text);
  const pick = (key, now, id, name, dot) => el("button", {className: id === "auto" ? "wide" : "", "aria-pressed": id === now, onclick: act("config", {[key]: id})},
    dot && el("i", {style: `background:linear-gradient(90deg,${dot})`}), name);
  return el("div", {className: "form"},
    el("h2", {}, T.appLanguage),
    el("div", {className: "langs", role: "group", "aria-label": T.appLanguage}, Object.entries(I18N).map(([id, x]) => pick("lang", S.lang, id, x.name))),
    el("h2", {}, T.theme),
    el("div", {className: "themes", role: "group", "aria-label": T.theme}, Object.entries(THEMES).map(([id, dot]) => pick("theme", c.theme, id, T.themes[id], dot))),
    el("p", {className: "soft"}, T.themeNote(T.themes[c.theme_light], T.themes[c.theme_dark])),
    el("h2", {}, T.ovTitle), el("p", {}, T.ovKey),
    check("overlay", T.ovShow),
    Object.entries(T.overlay).map(([id, name]) => el("label", {className: "sub"}, el("input", {type: "checkbox", checked: c.overlay_items.includes(id), disabled: !c.overlay,
      onchange: e => act("config", {overlay_items: Object.keys(T.overlay).filter(k => k === id ? e.target.checked : c.overlay_items.includes(k))})()}), name)),
    el("p", {className: "soft"}, T.ovNote),
    check("ask_feedback", T.askSetting),
    el("h2", {}, T.mic), el("p", {}, T.micState[S.mic] || T.micState.ask),
    el("button", {onclick: act("mic_settings")}, T.micChange),
    el("h2", {}, T.changeStoreLang),
    el("select", {"aria-label": T.changeStoreLang, disabled: !!S.busy.language, onchange: e => act("config", {game_language: e.target.value}, () => S.busy.language ? T.langApplying : T.saved)()},
      Object.entries({english: "en", french: "fr", ukrainian: "uk", russian: "ru"}).map(([id, code]) => el("option", {value: id, selected: S.store_language === id}, langName(code)))),
    el("p", {className: "soft"}, T.langDefaultNote),
    el("h2", {}, "Steam"),
    el("button", {disabled: !S.steam_running, onclick: act("stop_steam", {}, () => T.steamStopped)}, T.stopSteam),
    el("h2", {}, "Epic"),
    S.epic_signed_in ? el("p", {}, T.epicOk) : el("div", {}, el("p", {}, T.epicHow),
      el("div", {className: "row"}, el("a", {href: "https://legendary.gl/epiclogin", target: "_blank"}, T.epicOpen)),
      el("div", {className: "row"}, code, el("button", {className: "main", onclick: ev => act("epic_login", {code: code.value}, () => T.epicDone)(ev)}, T.signIn))),
    el("h2", {}, T.parts), setupBox(),
    el("h2", {}, T.base), el("p", {}, T.baseNote),
    Object.keys(S.refresh.errors || {}).length > 0 && el("p", {className: "issues"}, T.baseFailed(Object.keys(S.refresh.errors).join(", "))),
    el("button", {disabled: !!S.busy.refresh, onclick: act("refresh", {}, () => T.refreshStarted)}, T.refreshNow),
    el("h2", {}, T.mac), el("p", {}, T.macInfo(hw)),
    el("p", {}, `${T.translators}: ` + Object.entries(hw.backends).map(([k, v]) => `${B(k)} ${v ? T.yes : T.nope}`).join(", ") + "."),
    support());
}

// The common parts: Whisky, Wine, DXMT, Steam. Shown over the library until everything is there, later in the settings.
const setupLeft = () => S.setup.filter(x => !x[1]).length;
function setupBar() {
  const j = S.setup_job, box = el("div", {className: "dl full", id: "setup"}), track = el("i", {role: "progressbar", "aria-label": T.parts}, el("i"));
  if (!j || j.failed) return box;
  if (j.total) track.firstChild.style.width = 100 * j.done / j.total + "%"; else track.className = "moving";
  box.append(track, el("span", {}, (T.part[j.step] || T.partsStart) + (j.total ? `: ${Math.round(j.done / 1e6)} / ${Math.round(j.total / 1e6)} MB` : "")));
  return box;
}
function setupBox() {
  const j = S.setup_job, failed = j?.failed || {}, left = setupLeft();
  return [el("ul", {className: "parts"}, S.setup.map(([id, ok]) => el("li", {className: ok ? "ok" : ""}, T.part[id],
      el("span", {className: failed[id] ? "bad" : "soft"}, failed[id] ? failed[id] : ok ? T.setupDone : T.nope)))),
    j && !j.failed ? setupBar() : left > 0 && el("button", {className: "main", onclick: act("setup", {}, () => T.partsStart)}, left === S.setup.length ? T.partsInstall : T.partsRepair),
    left > 0 && el("p", {className: "soft"}, T.partsNote)];
}
// First start: parts, then the two accounts.
function guide() {
  const steam = S.setup.find(x => x[0] === "steam")[1];
  if (!setupLeft() && (S.steam_signed_in || S.epic_signed_in || S.games.length)) return [];
  return [el("div", {className: "form guide"}, el("h2", {}, T.guide), setupBox(),
    steam && el("div", {className: "row"}, el("button", {disabled: S.steam_signed_in, onclick: act("open_steam", {}, () => T.steamOpening)}, S.steam_signed_in ? T.steamOk : T.steamSignIn),
      el("button", {onclick: () => { view = "settings"; render(); }}, T.epicSignIn), el("button", {onclick: act("refresh", {}, () => T.refreshStarted)}, T.refreshNow)))];
}

function support() {
  const d = S.support, copy = text => async () => { await navigator.clipboard.writeText(text); say(T.copied); };
  return [el("h2", {}, T.support), el("p", {}, T.supportNote),
    el("div", {className: "row"}, d.repository && el("a", {href: d.repository, target: "_blank"}, T.repository), d.links.map(x => el("a", {href: x.url, target: "_blank"}, x.name))),
    d.wallets.map(x => el("div", {className: "wallet"}, el("b", {}, x.name), el("code", {}, x.address), el("button", {onclick: copy(x.address)}, T.copy)))];
}

function grid() {
  title();
  if (view === "settings") return [settings()];
  if (view === "tips") return S.suggestions.length ? [el("div", {className: "form"}, S.suggestions.map(s => tip(s, true)))] : [el("p", {className: "empty"}, T.noTips)];
  const q = $("q").value.trim().toLowerCase(), store = $("store").value;
  const list = S.games.filter(q ? () => true : VIEWS[view]).filter(g => (!store || g.store === store) && g.name.toLowerCase().includes(q))
    .sort((a, b) => isRunning(b) - isRunning(a) || !!loading(b.key) - !!loading(a.key) || SORT[S.config.sort](a, b) || a.name.localeCompare(b.name));
  title(list.length);
  const first = q ? [] : guide();
  if (!list.length) return first.length ? first : [el("p", {className: "empty"}, T.none)];
  const right = g => S.starting === g.key ? T.isStarting : isRunning(g) ? T.isRunning : loading(g.key) ? T.loading : g.installed ? (g.installed.ready ? T.isInstalled : T.loading) : g.score != null ? `${g.score}/100` : "";
  return first.concat(list.map(g => el("button", {className: isRunning(g) ? "card on" : "card", onclick: () => show(g.key), "aria-pressed": open === g.key}, art(g), loading(g.key) && bar(g.key),
    el("div", {}, el("b", {title: g.name}, g.name), el("span", {className: "meta"}, el("span", {className: "v " + g.verdict}, T.verdict[g.verdict]), el("span", {className: isRunning(g) ? "live" : ""}, right(g)))))));
}

// The running game, else the installed one played last: the usual next step is one click away.
function hero() {
  const box = $("hero"), ready = S.games.filter(g => g.installed?.ready);
  const g = S.games.find(isRunning) || ready.filter(x => x.last).sort((a, b) => b.last.start - a.last.start)[0];
  box.hidden = view !== "installed" || !!$("q").value.trim() || !g;
  if (box.hidden) return;
  const on = S.running_games.includes(g.key), wait = S.starting === g.key;
  if (box.dataset.key !== g.key) { box.dataset.key = g.key; box.replaceChildren(art(g), el("div", {className: "text"}), el("div", {className: "row"})); }
  box.children[1].replaceChildren(el("h2", {}, g.name),
    el("p", {}, wait ? T.isStarting : on ? T.isRunning : [T.lastPlayed(day(g.last.start)), g.minutes >= 60 && T.played(time(g.minutes * 60))].filter(Boolean).join(", ")));
  box.children[2].replaceChildren(on ? el("button", {className: "main", onclick: act("stop", {key: g.key}, () => T.stopping)}, T.stopGame)
      : el("button", {className: "main", disabled: !!S.starting, onclick: act("launch", {key: g.key, replace: false}, () => T.starting(g.name))}, wait ? T.isStarting : T.play),
    el("button", {onclick: () => show(g.key)}, T.details));
}

function title(n) {
  const name = view === "tips" ? T.tips : view === "settings" ? T.settings : T.views[view] || T.windowsViews[view];
  $("title").firstChild.textContent = name;
  $("title").lastChild.textContent = n == null ? "" : T.count(n);
}

const setupName = r => [r.level && (T.level[r.level] || T.customLevel), r.resolution, r.fps_cap ? T.fpsLimit(r.fps_cap) : T.noLimit, r.translator && B(r.translator)]
  .filter(Boolean).join(", ");

function report(r) {
  const head = [r.chip.replace("BASE", "").trim(), r.ram, r.backend && B({DXVK: "dxvk", DXMT: "dxmt", D3D_METAL: "d3dMetal"}[r.backend]),
    r.graphics && T.level[{ULTRA: "high"}[r.graphics] || r.graphics.toLowerCase()], r.resolution, r.fps && `${r.fps} FPS`].filter(Boolean).join(", ");
  return el("li", {}, el("b", {}, T.players_rating[r.rating]), `: ${head}`, r.note && el("div", {className: "soft", lang: "en"}, r.note));
}

// A Mac game needs no translators or Windows ratings, so its page shows Mac facts only.
function macPart(d) {
  const f = d.facts, yes = x => x === "true";
  const arch = yes(f.arch.mac_arm) ? T.arm : yes(f.arch.mac64) ? T.intel : yes(f.arch.mac32) ? T.bit32 : T.archUnknown;
  const wiki = T.rating[f.native] || T.rating[f.rosetta];
  return [el("h3", {}, T.macTitle), el("p", {}, arch), wiki && el("p", {}, `${T.macRating}: ${wiki}.`)];
}

// Extra launchers and Apple's toolkit. One button installs every missing launcher.
function needs(d) {
  const list = Object.entries(d.apps), missing = list.filter(x => !x[1]).map(x => x[0]), todo = d.profile.todo;
  const must = todo.includes("gptk"), gptk = must || todo.includes("gptk_optional"), c = S.component;
  if (!list.length && !gptk && !d.setup.length) return [];
  return [el("h3", {}, T.needs),
    gptk && el("div", {}, el("p", {}, must ? T.gptk : T.gptkBetter), el("ol", {}, T.gptkHow.map(x => el("li", {}, x))),
      el("p", {}, el("a", {href: "https://developer.apple.com/games/game-porting-toolkit/", target: "_blank"}, T.gptkLink))),
    el("ul", {}, list.map(([id, have]) => el("li", {}, have ? T.appReady(T.app[id]) : T.appMissing(T.app[id]))),
      d.setup.map(([id, done]) => el("li", {}, T.setup[id] + ": " + (done ? T.setupDone : id === "epic_account" ? T.setupSignIn : T.setupLater)))),
    c && c.stage !== "failed" ? componentBar() : missing.length > 0 && el("div", {}, c && el("p", {className: "bad"}, T.appFailed(T.app[c.app])),
      el("button", {className: "main", onclick: act("install_components", {key: d.key})}, T.appInstall(missing.length)))];
}

function componentBar() {
  const c = S.component, box = el("div", {className: "dl full", id: "component"}), track = el("i", {role: "progressbar", "aria-label": T.needs}, el("i"));
  if (!c) return box;
  const p = c.total ? 100 * c.done / c.total : 0, mb = n => Math.round(n / 1e6);
  // The vendor's installer does not report its progress, so its bar only moves.
  if (c.stage === "install") track.className = "moving";
  else { track.firstChild.style.width = p + "%"; track.setAttribute("aria-valuenow", Math.floor(p)); }
  box.append(track, el("span", {}, c.stage === "install" ? T.appInstalling(T.app[c.app]) : T.appLoading(T.app[c.app], Math.floor(p), mb(c.done), mb(c.total))));
  return box;
}

function windowsPart(d) {
  const pr = d.profile, f = d.facts, g = d.graphics, own = pr.reasons.includes("user_choice");
  const seen = [["Whisky", f.whisky], ["Wine", f.wine], ["CrossOver", f.crossover], ["Bridgeplay", f.bridgeplay]].filter(x => T.rating[x[1]]);
  return [
    el("h3", {}, T.how), el("ul", {}, pr.reasons.map(r => el("li", {}, T.reason[r]))),
    el("h3", {}, T.translator),
    pr.locked ? el("p", {}, B(pr.settings.graphicsBackend)) : el("select", {"aria-label": T.translator, onchange: e => act("profile", {key: d.key, graphicsBackend: e.target.value || null}, () => T.saved)()},
      el("option", {value: ""}, T.recommended(B(pr.recommended.backend), pr.recommended.source)),
      Object.entries(S.hardware.backends).filter(x => x[1]).map(([k]) => el("option", {value: k, selected: own && pr.settings.graphicsBackend === k}, B(k)))),
    g && el("h3", {}, T.graphics),
    g && el("select", {"aria-label": T.graphics, onchange: e => act("level", {key: d.key, level: e.target.value || null}, () => T.saved)()},
      el("option", {value: ""}, T.recommended(T.level[g.recommended], g.source)), Object.entries(T.level).map(([k, name]) => el("option", {value: k, selected: g.level === k}, name))),
    g && el("p", {className: "soft"}, T.graphicsNote),
    d.vibration != null && el("h3", {}, T.vibration), d.vibration != null && el("p", {}, T.vibrationNote),
    d.vibration != null && el("button", {disabled: !!S.running, onclick: act("vibration", {key: d.key, on: !d.vibration}, () => d.vibration ? T.vibOff : T.vibOn)}, d.vibration ? T.off : T.on),
    seen.length > 0 && el("h3", {}, T.wikis), seen.length > 0 && el("p", {}, seen.map(([k, v]) => `${k}: ${T.rating[v]}`).join(", ") + "."),
    f.agw_notes && el("p", {className: "soft", lang: "en"}, f.agw_notes),
  ];
}

const LANG_CODE = {"zh-CN": "zh-Hans", "zh-TW": "zh-Hant", "es-MX": "es-419"};
const langName = code => {
  const n = new Intl.DisplayNames(T.locale, {type: "language"}).of(LANG_CODE[code] || code);
  return n[0].toLocaleUpperCase(T.locale) + n.slice(1);
};

function gameLanguage(d) {
  const l = d.language;
  return [el("h3", {}, T.changeLang),
    el("select", {"aria-label": T.changeLang, disabled: !!S.busy.language, onchange: e => act("language", {key: d.key, language: e.target.value}, () => S.busy.language ? T.langApplying : T.saved)()},
      l.options.map(x => el("option", {value: x.id, selected: l.now === x.id}, langName(x.code) + (x.audio ? T.voiced : "")))),
    !l.known && el("p", {className: "soft"}, T.langUnknown)];
}

// Offered only when there is a choice. A monitor that is not connected now falls back to the main one.
function monitor(d) {
  const now = S.displays.find(x => x.id === d.display) || S.displays.find(x => x.main);
  return [el("h3", {}, T.display), el("div", {className: "row", role: "group", "aria-label": T.display}, S.displays.map(x =>
    el("button", {"aria-pressed": x === now, disabled: isRunning(d) && !(d.moves_live && S.running_games.includes(d.key)), onclick: act("display", {key: d.key, display: x.id})}, T.displayName(x) + (x.main ? ` (${T.displayMain})` : ""))))];
}

function panel() {
  const d = detail, p = $("panel");
  p.hidden = !d;
  if (!d) return;
  const busy = S.starting || S.running_games[0];
  const pr = d.profile, f = d.facts, win = pr.where === "windows", ready = d.installed?.ready;
  const wiki = (name, host, page) => page && el("a", {href: `https://www.${host}/wiki/${encodeURIComponent(page.replaceAll(" ", "_"))}`, target: "_blank"}, name);
  const links = [d.store === "steam" && f.players.length > 0 && el("a", {href: "https://macgamingdb.app/games/" + d.appid, target: "_blank"}, "MacGamingDB"),
    wiki("PCGamingWiki", "pcgamingwiki.com", f.pages.pcgw), wiki("AppleGamingWiki", "applegamingwiki.com", f.pages.agw)].filter(Boolean);
  const basis = Object.entries(pr.basis).map(([k, n]) => T.basis[k](n)).join(", ");
  p.replaceChildren(...[
    el("button", {className: "x", "aria-label": T.close, onclick: () => { open = detail = null; panel(); render(); }}, "×"), art(d),
    el("h2", {}, d.name),
    el("p", {className: "v " + pr.verdict}, T.verdict[pr.verdict] + (d.minutes >= 60 ? `, ${T.played(time(d.minutes * 60))}` : "")),
    el("p", {}, pr.score == null ? T.noScore : el("b", {}, T.score(pr.score)), basis && el("span", {className: "soft"}, ` (${basis})`)),
    S.downloads[d.key] && bar(d.key, true),
    !loading(d.key) && el("div", {className: "row"}, S.running_games.includes(d.key)
      ? el("button", {onclick: act("stop", {key: d.key}, () => T.stopping)}, T.stopGame)
      : d.installed
      ? el("button", {className: "main", disabled: !ready || !!S.starting, onclick: act("launch", {key: d.key, replace: !!busy}, () => T.starting(d.name))},
          S.starting === d.key ? T.isStarting : !ready ? T.stillLoading : busy ? T.replaceGame(shortName(busy)) : T.play)
      : el("button", {className: "main", onclick: act("install", {key: d.key}, () => d.store !== "steam" ? T.epicInstall : pr.branch ? T.branchInstall : T.steamInstall)}, S.downloads[d.key] ? T.dlResume : win ? T.install : T.installMac)),
    ready && busy && busy !== d.key && el("p", {className: "soft"}, S.starting ? T.waitStart(shortName(busy)) : T.unsaved),
    win && needs(d),
    ready && d.picks_monitor && S.displays.length > 1 && monitor(d),
    d.installed && el("div", {className: "row"}, d.installed.size > 0 && el("span", {}, T.takes((d.installed.size / 1e9).toLocaleString(T.locale, {maximumFractionDigits: 1}))),
      el("button", {onclick: act("files", {key: d.key})}, T.openFiles)),
    el("label", {}, el("input", {type: "checkbox", checked: d.overlay, onchange: e => act("overlay", {key: d.key, on: e.target.checked})()}), T.ovGame),
    gameLanguage(d),
    d.suggestions.filter(s => s.status === "open").map(s => tip(s)),
    win ? windowsPart(d) : macPart(d),
    d.fps.length > 0 && el("h3", {}, T.fpsBySettings),
    d.fps.length > 0 && el("table", {}, el("tr", {}, T.fpsCols.map(h => el("th", {}, h))),
      d.fps.map(r => el("tr", {}, [setupName(r), r.fps_avg, r.fps_low, r.gpu == null ? "?" : r.gpu + "%"].map(v => el("td", {}, String(v)))))),
    d.sessions.length > 0 && el("h3", {}, T.sessions),
    d.sessions.length > 0 && el("table", {}, el("tr", {}, T.cols.map(h => el("th", {}, h))),
      d.sessions.slice().reverse().map(s => el("tr", {}, [day(s.start), time(s.seconds), T.fb[s.feedback?.rating] || ""].map(v => el("td", {}, String(v)))))),
    el("h3", {}, T.players), f.players.length ? el("ul", {}, f.players.map(report)) : el("p", {className: "soft"}, T.playersNone),
    links.length > 0 && el("p", {}, links.flatMap((l, i) => i ? [", ", l] : [l])),
  ].flat().filter(x => x != null && x !== false && x !== ""));
}

function running() {
  const r = S.running, f = $("run"), others = S.running_games.filter(k => k !== r?.key);
  const rest = others.flatMap(k => [el("b", {}, nameOf(k)), el("button", {onclick: act("stop", {key: k}, () => T.stopping)}, T.stopGame)]);
  f.hidden = !r && !others.length && !S.starting;
  if (!r) return f.replaceChildren(...(S.starting ? [el("b", {}, nameOf(S.starting)), el("span", {}, T.isStarting)] : rest));
  const l = r.live || {};
  f.replaceChildren(el("b", {}, nameOf(r.key)), el("span", {}, l.fps == null ? T.noFps : `${Math.round(l.fps)} FPS`),
    el("span", {}, `GPU ${l.gpu ?? "?"}%`), el("span", {}, `CPU ${l.cpu ?? "?"}%`), l.gpu_c ? el("span", {}, `GPU ${l.gpu_c}°`) : "", l.cpu_c ? el("span", {}, `CPU ${l.cpu_c}°`) : "",
    el("span", {className: "gap"}), el("button", {onclick: act("hud")}, S.overlay ? T.hudHide : T.hudShow), el("button", {onclick: act("stop", {key: r.key}, () => T.stopping)}, T.stopGame), ...rest);
}

function language() {
  T = I18N[S.lang] || I18N.en;
  const t = S.config;
  document.documentElement.dataset.theme = t.theme !== "auto" ? t.theme : night.matches ? t.theme_dark : t.theme_light;
  document.documentElement.lang = S.lang;
  $("q").placeholder = T.search;
  $("q").setAttribute("aria-label", T.search);
  $("store").setAttribute("aria-label", T.store);
  $("store").options[0].textContent = T.stores;
  $("sort").setAttribute("aria-label", T.sort);
  $("sort").replaceChildren(...Object.entries(T.sorts).map(([id, name]) => el("option", {value: id, selected: S.config.sort === id}, name)));
  $("sort").options[2].hidden = $("sort").options[2].disabled = view === "native";
}

function render() { language(); side(); ask(); hero(); $("grid").replaceChildren(...grid()); running(); $("q").parentNode.hidden = $("sort").hidden = $("store").hidden = view === "tips" || view === "settings"; }
async function show(key) { open = key; detail = await call("game?key=" + encodeURIComponent(key)); panel(); render(); }
async function load() { S = await call("state"); stamp = S.stamp; if (open) detail = await call("game?key=" + encodeURIComponent(open)); render(); panel(); }

// Search covers the whole library, so the list must not stay under a narrower name such as "Installed".
$("q").oninput = () => { if ($("q").value.trim()) view = "all"; render(); };
$("store").onchange = render;
$("sort").onchange = e => act("config", {sort: e.target.value})();
setInterval(async () => {
  try {
    const l = await call("live"), was = !!S.busy.refresh, played = !!S.running;
    const failed = S.start_error?.code, asked = S.ask?.session, sig = x => JSON.stringify([x.running_games, x.starting, x.displays, Object.entries(x.downloads).map(([k, v]) => k + !!v.stopped), x.component && x.component.app + x.component.stage, x.setup_job && (x.setup_job.step || "") + !!x.setup_job.failed, x.mic]), before = sig(S);
    Object.assign(S, l);
    bars();
    $("machine").replaceWith(machine());
    if (S.component?.stage === "download") $("component")?.replaceWith(componentBar());
    $("setup")?.replaceWith(setupBar());
    if (S.start_error && S.start_error.code !== failed) say(T.error[S.start_error.code]);
    if (S.ask?.session !== asked) ask();
    // Never rebuild a form while someone is typing the Epic code into it.
    if (document.activeElement?.closest?.(".form,#panel select")) return running();
    if (l.stamp !== stamp || was !== !!l.busy.refresh || played !== !!l.running || before !== sig(l)) await load(); else running();
  } catch { /* the app window reports a stopped server */ }
}, 2500);
load().then(() => { if (!S.games.some(VIEWS.installed)) { view = "all"; render(); } if (!S.games.length && S.busy.refresh && !setupLeft()) say(T.building); });
