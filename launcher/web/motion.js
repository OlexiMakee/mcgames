// The game menu and the side menu slide in and the cards make room. The new layout is set at once and every visible
// card travels to its place by `transform` alone, which the graphics chip does without laying the page out again.
const TIME = 260, EASE = "cubic-bezier(.25,.8,.25,1)";
const calm = matchMedia("(prefers-reduced-motion: reduce)");
let flights = [], landing = 0;

export function glide(change, anchorKey) {
  const main = document.querySelector("main"), seen = r => r.width && r.bottom > 0 && r.top < innerHeight;
  const boxes = () => new Map([...main.querySelectorAll(".card,#title,header>*,#hero")].map(e => [e, e.getBoundingClientRect()]));
  const before = boxes();
  flights.forEach(a => a.cancel());
  change();
  // The rows change their length, so the page scrolls to keep one visible card where the eye left it.
  let after = boxes();
  const cards = [...before].filter(([e, r]) => e.key && after.has(e) && seen(r)), anchor = cards.find(([e]) => e.key === anchorKey) || cards[0];
  if (anchor && main.scrollTop) { main.scrollTop += after.get(anchor[0]).top - anchor[1].top; after = boxes(); }
  if (calm.matches) return;
  document.body.classList.add("moving");
  flights = [];
  for (const [e, to] of after) {
    const from = before.get(e);
    if (!from || !(seen(from) || seen(to))) continue;
    const dx = from.left - to.left, dy = from.top - to.top, k = e.key ? from.width / to.width : 1;
    if (!dx && !dy && k === 1 && from.width === to.width) continue;
    const start = {transform: `translate(${dx}px,${dy}px) scale(${k})`}, end = {transform: "none"};
    if (e.id === "hero") { start.width = from.width + "px"; end.width = to.width + "px"; }
    flights.push(e.animate([start, end], {duration: TIME, easing: EASE}));
  }
  clearTimeout(landing);
  landing = setTimeout(() => document.body.classList.remove("moving"), TIME);
}

export const fade = e => calm.matches || e.animate([{opacity: 0}, {opacity: 1}], {duration: 160, easing: "ease-out"});
