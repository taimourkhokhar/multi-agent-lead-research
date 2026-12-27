// The film: what the cursor does, where the camera looks, and the words above. one take.
const $ = (selector, root = document) => root.querySelector(selector);
const sleep = (ms) => new Promise((done) => setTimeout(done, ms)), frame = () => new Promise(requestAnimationFrame);
const OUT = "cubic-bezier(.23,1,.32,1)", SOFT = "cubic-bezier(.65,0,.25,1)", BASE = 0.8445;
const app = $("#app"), camera = $(".camera"), pointer = $(".pointer"), caption = $(".caption");
let at = { x: 1000, y: 700 }, view = { x: 0, y: 0, zoom: 1 };
const inApp = (selector) => $(selector, app.contentDocument), node = (target) => (typeof target === "string" ? inApp(target) : target);
const play = (what, frames, options) => what.animate(frames, { fill: "forwards", easing: OUT, ...options }).finished;
let begun = 0, before = 0;
/** The camera runs or rests. Marks remember when something should be heard. */
const film = (on) => { if (on) begun = performance.now(); else before += performance.now() - begun; window.filming = on; };
window.marks = []; const mark = (name, later = 0) => window.marks.push([name, (before + performance.now() - begun + later) / 1000]);

function say(words) {
  const old = caption.lastElementChild, fresh = document.createElement("span");
  if (window.filming) mark("words"); fresh.textContent = words; fresh.style.position = "absolute"; caption.append(fresh);
  if (old) play(old, [{ opacity: 1, transform: "none" }, { opacity: 0, transform: "translateY(-26px)" }], { duration: 240 }).then(() => old.remove());
  play(fresh, [{ opacity: 0, transform: "translateY(30px)" }, { opacity: 1, transform: "none" }], { duration: 480, delay: 90, fill: "both" });
}
/** Looks at a point of the page, closer or wider. */
function look(x, y, zoom, duration = 900) {
  const scale = BASE * zoom, left = Math.min(0, Math.max(1216 - 1440 * scale, 608 - x * scale)), top = Math.min(0, Math.max(684 - 810 * scale, 342 - y * scale)), to = { x: left, y: top, zoom };
  const css = (v) => `translate(${v.x}px,${v.y}px) scale(${BASE * v.zoom})`, moving = play(camera, [{ transform: css(view) }, { transform: css(to) }], { duration, easing: SOFT }); view = to; return moving;
}
const send = (type, target = null) => { const doc = app.contentDocument, hit = target ?? doc.elementFromPoint(at.x, at.y); hit?.dispatchEvent(new app.contentWindow.PointerEvent(type, { bubbles: true, cancelable: true, pointerId: 1, pointerType: "mouse", isPrimary: true, clientX: at.x, clientY: at.y })); };
const put = () => { pointer.style.transform = `translate(${at.x}px,${at.y}px)`; };
/** The cursor goes along a light curve, and the page feels it as a real mouse. */
async function travel(x, y, duration, target = null) {
  const from = { ...at }, start = performance.now(), bend = Math.min(60, Math.hypot(x - from.x, y - from.y) * 0.1);
  for (let t = 0; t < 1;) { await frame(); t = Math.min(1, (performance.now() - start) / duration); const k = t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2; at = { x: from.x + (x - from.x) * k, y: from.y + (y - from.y) * k - Math.sin(k * Math.PI) * bend }; put(); send("pointermove", target); }
}
async function moveTo(target, duration = 620, { dx = 0.5, dy = 0.55 } = {}) { const b = node(target).getBoundingClientRect(); await travel(b.left + b.width * dx, b.top + b.height * dy, duration); }
function pressed() { mark("click"); play($(".press"), [{ opacity: 0.9, transform: "scale(.3)" }, { opacity: 0, transform: "scale(1.35)" }], { duration: 460 }); play($(".pointer svg"), [{ transform: "scale(1)" }, { transform: "scale(.82)" }, { transform: "scale(1)" }], { duration: 240 }); }
async function click(target, duration, where) { await moveTo(target, duration, where); pressed(); await sleep(90); node(target).dispatchEvent(new app.contentWindow.MouseEvent("click", { bubbles: true, cancelable: true })); await sleep(120); }

const rise = (nodes, gap = 110, wait = 120) => nodes.forEach((n, i) => play(n, [{ opacity: 0, transform: "translateY(44px)" }, { opacity: 1, transform: "none" }], { duration: 700, delay: wait + i * gap, fill: "both" }));
/** The small page beside the big words: the marker goes over the sentence, then the number lands. */
function note(card, wait) {
  play($(".page", card), [{ opacity: 0, transform: "translateY(120px) rotate(9deg)" }, { opacity: 1, transform: "rotate(3deg)" }], { duration: 800, delay: wait, fill: "both" });
  play($("b", card), [{ backgroundSize: "0 100%" }, { backgroundSize: "100% 100%" }], { duration: 800, delay: wait + 650, fill: "both", easing: SOFT });
  play($("sup", card), [{ opacity: 0, transform: "scale(2) rotate(-16deg)" }, { opacity: 1, transform: "scale(1) rotate(-6deg)" }], { duration: 320, delay: wait + 1350, fill: "both", easing: "cubic-bezier(.3,1.3,.5,1)" });
}
const win = () => app.contentWindow, log = () => win().footnote.run.log, until = async (test) => { while (!test()) await sleep(16); };
async function load() { const loaded = new Promise((done) => app.addEventListener("load", done, { once: true })); app.src = "/"; await loaded; await until(() => win().footnote?.run.log); inApp("#hold").click(); await document.fonts.ready; await sleep(100); }
/** Cuts out a part of the run: a blue sheet goes over the window, and time passes behind it. */
async function skip(test, words) {
  const sheet = $(".sweep"); await play(sheet, [{ transform: "translateX(-101%)" }, { transform: "none" }], { duration: 260, easing: SOFT }); film(false); await until(test); film(true); say(words); mark("row");
  play(sheet, [{ transform: "none" }, { transform: "translateX(101%)" }], { duration: 380, easing: SOFT });
}
const has = (who, many) => log().filter((e) => e.who === who).length >= many, leads = (n) => has("lead", n);

async function story() {
  const opening = $("#opening"), ending = $("#ending"); put(); pointer.style.opacity = 0; await load();
  film(true); note(opening, 250); mark("right", 1600); await sleep(3100);
  say("You give the team one goal"); inApp("#hold").click(); await play(opening, [{ clipPath: "inset(0 0 0 0)" }, { clipPath: "inset(0 0 100% 0)" }], { duration: 700, easing: SOFT }); opening.hidden = true;
  await until(() => has("scout", 1)); say("The Scout searches"); mark("block0");
  await until(() => leads(2)); say("Three Readers work at the same time"); mark("block1");
  await until(() => has("reader", 3)); await sleep(500); say("Every fact needs the exact sentence"); mark("proof", 200); look(1010, 330, 1.22, 1100); await sleep(4300); look(720, 405, 1, 900);
  await until(() => leads(3)); say("The Critic looks for reasons against"); mark("block2"); await until(() => has("critic", 3)); mark("wrong", 1100); await sleep(2100); mark("wrong", 1100);
  const again = () => log().findLastIndex((e) => e.who === "lead" && e.next === "scout") > 3; await sleep(2300);
  await skip(again, "Not enough? The Lead tries again"); await sleep(4100);
  await skip(() => log().at(-1).who === "lead" && log().at(-1).next === "writer", "The Writer uses only proven facts"); await until(() => win().footnote.run.waiting); await sleep(500);
  say("Click any fact to see its proof"); pointer.style.opacity = 1; at = { x: 900, y: 640 }; put(); await click(".firms li[data-k] .p", 800); mark("proof", 200); await sleep(2300); await click("#proof form button", 560); await sleep(250);
  say("Nothing is saved before you say yes"); await moveTo("#text", 520, { dy: .3 }); await sleep(500); await click("#yes", 700); mark("stamp", 100); await sleep(2300);
  await click("#live", 720); say("It can search the real internet too"); await until(() => inApp("#start").open); mark("block3", 100); await sleep(500); await moveTo(".where label", 560); await sleep(500); await moveTo("[data-try='1']", 480); pressed(); inApp("[data-try='1']").click(); await sleep(1500);
  ending.hidden = false; play(ending, [{ clipPath: "inset(100% 0 0 0)" }, { clipPath: "inset(0 0 0 0)" }], { duration: 650, easing: SOFT }); rise([...ending.querySelectorAll("h1 span"), $("p", ending)], 330, 420); note(ending, 500); mark("stamp", 1900); await sleep(5400); film(false);
}
story().then(() => { window.finished = true; }, (error) => { window.failed = String(error.stack ?? error); });
