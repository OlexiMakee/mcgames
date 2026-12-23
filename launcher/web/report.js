// Option + double click, or Option + click with two fingers, on anything: a small menu at the pointer to report a bug
// or ask for a feature. The report goes to the developer's log with the exact element and the code that drew it.
import {el, trace} from "./dom.js";
import {S, T, call, redraw, say, ui} from "./state.js";

const cut = (text, n) => (text || "").replace(/\s+/g, " ").trim().slice(0, n);

// CSS path from the nearest id. Classes are left out: a position is enough and stays short.
function path(e) {
  const steps = [];
  for (; e && e !== document.documentElement; e = e.parentElement) {
    if (e.id) {
      steps.unshift("#" + e.id);
      break;
    }
    const same = e.parentElement ? [...e.parentElement.children].filter(x => x.nodeName === e.nodeName) : [e];
    const tag = e.nodeName.toLowerCase();
    steps.unshift(same.length > 1 ? `${tag}:nth-of-type(${same.indexOf(e) + 1})` : tag);
  }
  return steps.join(" > ");
}

// The closest heading above the element, inside the same part of the page.
function heading(e) {
  for (let box = e; box && box !== document.body; box = box.parentElement) {
    const above = [...box.querySelectorAll("h1,h2,h3")].filter(
      h => h === e || h.contains(e) || h.compareDocumentPosition(e) & Node.DOCUMENT_POSITION_FOLLOWING,
    );
    if (above.length) return cut(above.at(-1).textContent, 120);
  }
  return "";
}

// Everything an agent needs to find the element. What is typed into a field is never read.
function describe(e) {
  let drawn = e;
  while (drawn && !drawn.from) drawn = drawn.parentElement;
  const kind = e.type && e.nodeName === "INPUT" ? `[type=${e.type}]` : "";
  const name = e.getAttribute("aria-label") || e.title || "";
  return {
    code: drawn?.from,
    path: path(e),
    element: e.nodeName.toLowerCase() + kind + [...e.classList].map(c => "." + c).join(""),
    words: cut(name || (e.nodeName === "SELECT" ? e.selectedOptions[0]?.text : e.textContent), 160),
    heading: heading(e),
    page: ui.view,
    tab: ui.view === "settings" ? ui.tab : "",
    game: e.closest("#panel") ? ui.open : e.closest(".card")?.key,
    window: `${innerWidth}x${innerHeight}`,
    theme: document.documentElement.dataset.theme,
    lang: S.lang,
  };
}

// The menu itself: first the kind, then the message.
function open(x, y, e) {
  // The page is drawn once more with every element noting the line that made it.
  trace(redraw);
  const where = describe(e);
  // A frame of its own: a class on the element would go with the next drawing of the page.
  const r = e.getBoundingClientRect(),
    frame = el("i", {className: "pointed"});
  frame.style.cssText = `left:${r.left}px;top:${r.top}px;width:${r.width}px;height:${r.height}px`;
  document.body.append(frame);
  const end = () => {
    frame.remove();
    box.remove();
  };
  const place = () => {
    const r = box.getBoundingClientRect();
    box.style.left = Math.max(8, Math.min(x, innerWidth - r.width - 8)) + "px";
    box.style.top = Math.max(8, Math.min(y, innerHeight - r.height - 8)) + "px";
  };
  const write = kind => {
    const text = el("textarea", {rows: 4, placeholder: T.report.hint[kind], "aria-label": T.report[kind]});
    const send = async () => {
      if (!text.value.trim()) return text.focus();
      try {
        await call("report", {kind, text: text.value, where});
        end();
        say(T.report.sent);
      } catch {
        fault.hidden = false;
      }
    };
    const fault = el("p", {className: "bad", hidden: true}, T.error.failed);
    text.onkeydown = k => k.key === "Enter" && (k.metaKey || k.ctrlKey) && send();
    box.replaceChildren(
      el("b", {}, T.report[kind]),
      el(
        "p",
        {className: "soft"},
        [where.heading, where.words].filter(Boolean).join(": ").slice(0, 90) || where.element,
      ),
      text,
      fault,
      el(
        "div",
        {className: "row"},
        el("button", {onclick: end}, T.cancel),
        el("button", {className: "main", onclick: send}, T.report.send),
      ),
    );
    place();
    text.focus();
  };
  const box = el(
    "dialog",
    {
      className: "report",
      "aria-label": T.report.title,
      oncancel: end,
      onmousedown: m => m.target === box && outside(m),
    },
    el("button", {onclick: () => write("bug")}, T.report.bug),
    el("button", {onclick: () => write("feature")}, T.report.feature),
  );
  const outside = m => {
    const r = box.getBoundingClientRect();
    if (m.clientX < r.left || m.clientX > r.right || m.clientY < r.top || m.clientY > r.bottom) end();
  };
  document.body.append(box);
  box.showModal();
  place();
}

// Buttons that are off swallow the mouse, so they let it through while Option is held.
const aim = on => document.body.classList.toggle("aim", on);

// With Option held no click does its usual work: the first click of a double one must not press the button.
export function listen() {
  const mine = e => e.altKey && S && !e.target.closest?.(".report");
  const stop = e => {
    e.preventDefault();
    e.stopImmediatePropagation();
  };
  const show = e => {
    if (document.querySelector(".report")) return;
    aim(false);
    const under = document.elementFromPoint(e.clientX, e.clientY);
    if (under) open(e.clientX, e.clientY, under.closest("svg") || under);
  };
  for (const name of ["pointerdown", "mousedown", "pointerup", "mouseup", "click", "dblclick", "contextmenu"])
    addEventListener(
      name,
      e => {
        if (!mine(e)) return;
        stop(e);
        if (name === "dblclick" || name === "contextmenu") show(e);
      },
      true,
    );
  addEventListener("keydown", e => e.key === "Alt" && aim(true));
  addEventListener("keyup", e => e.key === "Alt" && aim(false));
  addEventListener("blur", () => aim(false));
}
