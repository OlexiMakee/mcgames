// One suggestion for a game, with its answer buttons.
import {el} from "./dom.js";
import {T, act} from "./state.js";
import {translator} from "./format.js";

// Advice after a session, with buttons to accept or refuse it.
export function tip(s) {
  const ch = s.change,
    name = ch?.graphicsBackend && translator(ch.graphicsBackend),
    level = ch?.level && T.level[ch.level];
  return el(
    "div",
    {key: s.id, className: "tip"},
    el("p", {}, T.tip[s.code](s.facts, name, level)),
    el(
      "div",
      {className: "row"},
      ch &&
        el(
          "button",
          {className: "main", onclick: act("suggestion", {id: s.id, accept: true}, () => T.applied)},
          ch.rollback ? T.rollback : T.apply,
        ),
      el("button", {onclick: act("suggestion", {id: s.id, accept: false})}, ch ? T.no : T.ok),
    ),
  );
}
