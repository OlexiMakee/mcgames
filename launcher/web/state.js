// What the server said last, what the person opened, and the way to ask the server for something.
import {I18N} from "./i18n.js";
import {glide} from "./motion.js";

export const $ = id => document.getElementById(id);
export let S = null,
  T = I18N.en;
export const ui = {
  view: "installed",
  open: null,
  detail: null,
  query: "",
  store: "",
  note: "",
  sizes: {},
  tab: "general",
};
export const put = part => {
  S = {...S, ...part};
  T = I18N[S.lang] || I18N.en;
};

const token = location.hash.slice(1);
export const call = async (path, body) => {
  const r = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    headers: {"X-Token": token},
    body: body && JSON.stringify(body),
  });
  const j = await r.json();
  if (!r.ok) throw Object.assign(new Error(j.error), {code: j.error});
  return j;
};

let paint = () => {};
export const onChange = f => {
  paint = f;
};
export const redraw = () => paint();
export const say = text => {
  ui.note = text;
  $("note").textContent = text;
  $("note").hidden = !text;
};

// Loads the page of the open game.
export const details = key => call("game?key=" + encodeURIComponent(key));
// Loads the whole state and draws the page again.
export async function load() {
  put(await call("state"));
  if (ui.open) ui.detail = await details(ui.open);
  redraw();
}

// A handler that sends the action, loads the result and says how it went. `done`: words, or a function of the answer.
export const act = (path, body, done) => async ev => {
  const b = ev?.currentTarget;
  if (b) b.disabled = true;
  // Some work answers only when it is done; the page shows at once that it has begun.
  const begun = setTimeout(async () => {
    try {
      put(await call("live"));
      redraw();
    } catch {
      /* The answer of the work itself tells what is wrong. */
    }
  }, 250);
  try {
    const reply = await call(path, body || {});
    await load();
    say((typeof done === "function" ? done(reply.result) : done) || "");
  } catch (e) {
    say(T.error[e.code] || T.error.failed);
  } finally {
    clearTimeout(begun);
    if (b) b.disabled = !!b.props?.disabled;
  }
};

// Remembered between starts. The page changes at once and does not wait for the answer.
export function flip(key, moves) {
  const on = !S[key],
    change = () => {
      put({[key]: on});
      redraw();
    };
  moves ? glide(change) : change();
  call("config", {[key]: on}).catch(() => {});
}
