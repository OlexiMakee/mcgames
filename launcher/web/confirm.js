// A question before something that cannot be undone. `text` may be elements. -> true when the person agreed
import {el} from "./dom.js";
import {T} from "./state.js";

// A question over the page before something that cannot be undone at once.
export const confirm = (title, text, yes) =>
  new Promise(done => {
    const box = el(
      "dialog",
      {"aria-label": title, onclick: e => e.target === box && end(false), oncancel: () => end(false)},
      el(
        "div",
        {},
        el("h2", {}, title),
        typeof text === "string" ? el("p", {}, text) : text,
        el(
          "div",
          {className: "row"},
          el("button", {autofocus: true, onclick: () => end(false)}, T.cancel),
          el("button", {className: "danger", onclick: () => end(true)}, yes),
        ),
      ),
    );
    const end = answer => {
      box.remove();
      done(answer);
    };
    document.body.append(box);
    box.showModal();
  });
