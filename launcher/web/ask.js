// Asked once after the game closes; the second step appears only when something was wrong.
import {el} from "./dom.js";
import {S, T, act, redraw} from "./state.js";
import {nameOf} from "./format.js";

let answer = null;
// After a game: how it went, and which problems there were. The answer changes its score.
export function ask() {
  const a = S.ask;
  if (!a) {
    answer = null;
    return null;
  }
  if (answer?.session !== a.session)
    answer = {session: a.session, rating: a.early ? "bad" : null, problems: new Set(a.early ? ["crash"] : [])};
  const send = rating =>
    act(
      "feedback",
      {session: a.session, rating, problems: rating === "good" ? [] : [...answer.problems]},
      () => rating && T.thanks,
    );
  const toggle = id => {
    answer.problems.has(id) ? answer.problems.delete(id) : answer.problems.add(id);
    redraw();
  };
  return [
    el("b", {}, T.ask(nameOf(a.key))),
    el("p", {className: "soft"}, T.askNote),
    el(
      "div",
      {className: "row"},
      Object.entries(T.ans).map(([id, name]) =>
        el(
          "button",
          {
            "aria-pressed": answer.rating === id,
            onclick:
              id === "good"
                ? send("good")
                : () => {
                    answer.rating = id;
                    redraw();
                  },
          },
          name,
        ),
      ),
      el("button", {className: "plain", onclick: act("feedback", {session: a.session, rating: null})}, T.skip),
    ),
    answer.rating && [
      el("p", {}, T.whatWrong),
      el(
        "div",
        {className: "row"},
        Object.entries(T.problem).map(([id, name]) =>
          el("button", {"aria-pressed": answer.problems.has(id), onclick: () => toggle(id)}, name),
        ),
      ),
      el("div", {className: "row"}, el("button", {className: "main", onclick: send(answer.rating)}, T.send)),
    ],
  ];
}
