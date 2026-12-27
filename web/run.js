// Plays a run: the recorded one from example.json, or a live one that comes from the server step by step.
{
const $ = (s, r = document) => r.querySelector(s), all = (s, r = document) => [...r.querySelectorAll(s)], body = document.body, main = $("main"), room = $(".room"), links = $(".links"), calm = matchMedia("(prefers-reduced-motion: reduce)").matches, big = () => innerWidth > 1020;
const OK = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="m3.500 8.500 3 3 6-7"/></svg>', NO = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="m4 4 8 8M12 4l-8 8"/></svg>', WHAT = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M5.500 6a2.500 2.500 0 1 1 3.500 2.300c-.7.300-1 .700-1 1.500M8 12.800v.1"/></svg>', FOUND = '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="7.500" fill="#24a862"/><path d="m4.800 8.200 2.300 2.300 4.200-4.700" fill="none" stroke="#fff" stroke-width="1.900" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const ICON = { scout: '<svg viewBox="0 0 24 24"><circle cx="10.500" cy="10.500" r="6.500"/><path d="m15.500 15.500 5 5"/></svg>', reader: '<svg viewBox="0 0 24 24"><path d="M12 6.500C10 5 7 4.500 3.500 4.700v13.600c3.500-.2 6.500.3 8.500 1.900 2-1.600 5-2.100 8.500-1.900V4.700C17 4.500 14 5 12 6.500v13.700"/></svg>', critic: '<svg viewBox="0 0 24 24"><path d="M12 3.500 20 6.500v5.500c0 4.500-3.200 7.500-8 9-4.800-1.500-8-4.500-8-9V6.500Z"/><path d="M12 8.500v4M12 15.800v.1"/></svg>', writer: '<svg viewBox="0 0 24 24"><path d="M4 20l1-4.500L16.500 4a2 2 0 0 1 3 0l.5.500a2 2 0 0 1 0 3L8.500 19Z"/><path d="m14.500 6 3.500 3.500"/></svg>' };
const TEAM = { scout: ["Scout", "Finds companies"], reader: ["3 Readers", "Read websites, collect proof"], critic: ["Critic", "Looks for reasons against"], writer: ["Writer", "Writes the emails"] }, ROLE = { scout: "scout", readers: "reader", critic: "critic", writer: "writer" };
const SPOT = { one: [[4, 3, 92, 94, 0]], reader1: [[14, 3, 72, 92, 3]], reader2: [[2, 4, 46, 90, 7], [52, 4, 46, 90, -7]], reader3: [[0, 5, 32, 88, 9], [34, 1, 32, 92, 0], [68, 5, 32, 88, -9]], pair: [[0, 3, 55, 92, 5], [58, 9, 42, 74, -5]], stack: [[4, 19, 92, 72, 0], [8, 12, 84, 68, 0], [12, 5, 76, 66, 0]] };
$(".team").innerHTML = Object.entries(TEAM).map(([k, [n, t]]) => `<li data-k="${k}"><i class="ico">${ICON[k]}</i><div><b>${n}</b><span>${t}</span></div><em></em></li>`).join("");
class Stopped extends Error {}
let run = {}, session = 0, held = false, open = new Map(), bands = [], tasks = [], last = performance.now(), began = 0;
const svg = (tag, at) => { const n = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const k in at) n.setAttribute(k, at[k]); return n; }, name = (shop) => SHOPS[shop]?.name ?? shop, photo = (shop) => SHOPS[shop]?.photo ? `<img src="img/${SHOPS[shop].photo}.webp" alt="">` : `<span class="tile" aria-hidden="true">${letter(SHOPS[shop] ?? { name: shop })}</span>`;
/** On the real internet the page learns the companies step by step, like the team. */
function learn(e) {
  if (e.who === "scout") e.found.forEach((p) => { SHOPS[shopOf(p.url)] ??= { name: shopOf(p.url), real: true, pages: {} }; });
  const shop = SHOPS[e.shop]; if (!shop?.real) return; if (e.name) shop.name = e.name; if (e.weak?.length && run.firms[e.shop]) run.firms[e.shop].facts = run.firms[e.shop].facts.filter((f) => !e.weak.includes(f.sentence)); Object.entries(e.views ?? {}).forEach(([url, lines]) => { shop.pages[pathOf(url)] = lines; });
}
/** Waits, but stands still while the person has pressed Pause, and ends when another run has started. */
async function wait(ms) { const me = session; let left = calm ? Math.min(ms, 500) : ms, then = performance.now(); while (left > 0) { await new Promise((d) => setTimeout(d, Math.min(left, 60))); if (me !== session) throw new Stopped(); const now = performance.now(); if (!held) left -= now - then; then = now; } }
const appear = (n, delay = 0, from = "translateX(-22px) scale(.96)") => calm || n.animate([{ opacity: 0, transform: from }, { opacity: 1, transform: "none" }], { duration: 440, delay, fill: "backwards", easing: "cubic-bezier(.2,.85,.25,1)" });

// ---- Windows of the agents
function place(n, [l, t, w, h, turn]) { Object.assign(n.style, { left: `${l}%`, top: `${t}%`, width: `${w}%`, height: `${h}%`, transform: big() ? `rotateY(${turn}deg)` : "" }); }
function show(list) {
  const keep = new Set(list.map((w) => w.k)); for (const [k, n] of open) if (!keep.has(k)) { open.delete(k); if (calm) n.remove(); else n.animate([{ opacity: 1, translate: "0 0", scale: 1 }, { opacity: 0, translate: "0 -34px", scale: .93 }], { duration: 280, easing: "ease-in", fill: "forwards" }).finished.then(() => n.remove()); }
  list.forEach((w, i) => { let n = open.get(w.k); if (!n) { n = document.createElement("article"); n.innerHTML = `<div class="top">${ICON[w.role]}<b></b><span></span><i></i></div><div class="web"></div>`; place(n, big() || list.length < 2 ? w.spot : w.role === "critic" ? [i * 3, i * 47, 97, i ? 52 : 45, 0] : [i * (18 / list.length), i * (26 / list.length), 82, 74, 0]); n.style.zIndex = w.role === "writer" ? 9 - i : i; room.append(n); open.set(w.k, n); if (!calm) n.animate([{ opacity: 0, translate: "-110px 36px", scale: .74 }, { opacity: 1, offset: .4 }, { opacity: 1, translate: "0 0", scale: 1 }], { duration: 680, delay: 90 + i * 120, easing: "cubic-bezier(.2,.85,.25,1)", fill: "backwards" }); } n.className = `win ${w.cls ?? ""}`; $(".top b", n).textContent = w.name; $(".top span", n).textContent = w.what ?? ""; $(".web", n).innerHTML = w.html + '<div class="scan"></div>'; });
}
const change = (k, { html, what, cls }) => { const n = open.get(k); if (!n) return; if (what !== undefined) $(".top span", n).textContent = what; if (cls) n.classList.add(cls); if (html !== undefined) $(".web", n).innerHTML = html + '<div class="scan"></div>'; return n; };
const light = (n) => requestAnimationFrame(() => all("mark", n).forEach((m) => m.classList.add("on")));

// ---- The list of companies
const firm = (shop) => (run.firms[shop] ??= { shop, facts: [], pick: true }), fit = (f) => f.facts.find((x) => x.kind === "fits");
function companies() {
  const list = Object.values(run.firms), good = list.filter((f) => f.facts.length && fit(f) && f.verdict?.verdict !== "drop"), sure = good.filter((f) => f.verdict?.verdict === "take"), out = list.filter((f) => f.verdict?.verdict === "drop"), rest = run.over ? 0 : Math.max(0, Math.min(3, run.want - good.filter((f) => f.verdict?.verdict !== "ask").length)), box = $(".firms"), before = new Set(all("li[data-k]", box).map((n) => n.dataset.k));
  box.innerHTML = good.map((f) => { const p = fit(f), v = f.verdict, ask = v?.verdict === "ask", state = f.saved ? "Saved" : run.saved && f.email ? "Not chosen" : ask ? "Unclear, you decide" : v ? "Checked by the Critic" : "Not checked yet"; return `<li data-k="${safe(f.shop)}" class="${run.selected === f.shop ? "open" : ""}"><button type="button" class="h" data-open="${safe(f.shop)}">${photo(f.shop)}<span><b>${safe(name(f.shop))}</b><span>${state}</span></span></button>${run.waiting && f.email && !run.saved ? `<button type="button" class="c" role="checkbox" aria-checked="${f.pick}" data-pick="${safe(f.shop)}" aria-label="Take ${safe(name(f.shop))}">${OK}</button>` : ""}<button type="button" class="p ${ask ? "q" : ""}" data-proof="${safe(f.shop)}" ${ask ? 'data-why="1"' : ""}><sup>${ask ? "?" : 1}</sup>${safe(ask ? v.why : p.claim)}<small>${FOUND}Word for word on ${safe(shortPath(ask ? v.url : p.url))}</small></button></li>`; }).join("") + Array.from({ length: rest }, () => '<li class="none">Still looking</li>').join("");
  all("li[data-k]", box).forEach((n) => before.has(n.dataset.k) || run.quiet || appear(n, 260));
  $(".outs").hidden = !out.length; $(".outs h3").textContent = `Dropped by the Critic: ${out.length}`; $(".outs ul").innerHTML = out.map((f) => `<li><button type="button" data-proof="${safe(f.shop)}" data-why="1">${photo(f.shop)}<span><b>${safe(name(f.shop))}</b><span>${safe(f.verdict.why)}</span></span></button></li>`).join("");
  const picked = good.filter((f) => f.pick && f.email), yes = $("#yes"); yes.disabled = !run.waiting || run.saved || !picked.length; yes.textContent = run.saved ? "Saved" : run.waiting ? (picked.length ? `Approve ${picked.length}` : "Nothing chosen") : "Approve";
  $(".end p").textContent = run.saved ? (run.live ? `Saved to ${run.where}.` : "This is a recorded run. Nothing is really sent.") : run.waiting ? "Open a company to read and change its email." : `${sure.length} of ${run.want} ready`;
}

// ---- The lines: blue from the Lead to an agent, yellow from a sentence to its company
const at = (n) => { const r = n.getBoundingClientRect(), o = links.getBoundingClientRect(); return { l: r.left - o.left, r: r.right - o.left, t: r.top - o.top, b: r.bottom - o.top }; };
function clearLines() { bands.forEach((b) => b.p.remove()); tasks.forEach((t) => t.g.remove()); bands = []; tasks = []; }
function work(role, keys) { tasks.forEach((t) => t.g.remove()); began = performance.now(); tasks = big() ? keys.map((k, i) => { const g = svg("g", {}), a = svg("path", { fill: "none", stroke: "#2743ff", "stroke-width": 2.500, opacity: .8, "stroke-linecap": "round" }), dot = svg("circle", { r: 6, fill: "#2743ff" }); g.append(a, dot); links.append(g); return { k, g, a, dot, i, role }; }) : []; }
function band(mark, shop) { if (!mark || !big()) return; const p = svg("path", { fill: "#ffe84a", opacity: .92 }); links.append(p); bands.push({ mark, shop, p, t: 0, rest: 0 }); }
function lines(now) {
  const dt = Math.min(.05, (now - last) / 1000), u = (now - began) / 1000; last = now;
  if (big()) {
    tasks.forEach((q) => { const n = open.get(q.k), li = $(`.team li[data-k="${q.role}"]`); if (!n || !li) { q.g.style.opacity = 0; return; } const a = at($(".ico", li)), w = at(n), x0 = at($(".lead")).r - 1, y0 = (a.t + a.b) / 2 + (q.i - (tasks.length - 1) / 2) * 7, x1 = q.i ? w.l + 26 : w.l + 1, y1 = q.i ? w.b : Math.max(w.t + 60, Math.min(w.b - 40, y0)), low = main.clientHeight - 6 - (tasks.length - q.i) * 5; q.a.setAttribute("d", q.i ? `M${x0} ${y0}C${x0 + 22} ${y0} ${x0 + 4} ${low} ${x0 + 40} ${low}L${x1 - 26} ${low}Q${x1} ${low} ${x1} ${y1 + 1}` : `M${x0} ${y0}C${x0 + 16} ${y0} ${x1 - 16} ${y1} ${x1} ${y1}`); const long = q.a.getTotalLength(), k = calm ? 1 : Math.min(1, Math.max(0, (u - .1 - q.i * .12) / .55)); q.a.setAttribute("stroke-dasharray", `${long * k} ${long}`); const p = q.a.getPointAtLength(long * k); q.dot.setAttribute("cx", p.x); q.dot.setAttribute("cy", p.y); q.g.style.opacity = 1; });
    bands.forEach((b) => { b.t = calm ? 1 : Math.min(1, b.t + dt / .62); if (b.t === 1) b.rest += dt; const sup = $(`.firms li[data-k="${CSS.escape(b.shop)}"] sup`), win = b.mark.closest(".win"); if (!b.mark.isConnected || !sup || ![...open.values()].includes(win)) { b.p.style.opacity = 0; return; } const slim = Math.min(1, Math.max(0, (b.rest - .75) / .4)), q = slim * slim * (3 - 2 * slim), o = links.getBoundingClientRect(), rs = [...b.mark.getClientRects()]; if (!rs.length) return; const best = rs.reduce((x, y) => (y.right > x.right ? y : x)), s = sup.getBoundingClientRect(), k = 1 - (1 - b.t) ** 3, x0 = best.right - o.left - 4, y0 = best.top - o.top, h = best.height, x1 = s.left - o.left + 2, y1 = s.top - o.top + 2, cx = (x0 + x1) / 2, cut = (a, z) => { const l = (p, r) => p + (r - p) * k, A = [x0, a], B = [cx, a], C = [cx, z], D = [x1, z], m = (p, r) => [l(p[0], r[0]), l(p[1], r[1])], AB = m(A, B), BC = m(B, C), CD = m(C, D), P = m(AB, BC), Q = m(BC, CD); return [A, AB, P, m(P, Q)]; }, a = cut(y0 + q * (h / 2 - 1.500), y1 + q * 7), z = cut(y0 + h - q * (h / 2 - 1.500), y1 + 17 - q * 7); b.p.setAttribute("d", `M${a[0]}C${a[1]} ${a[2]} ${a[3]}L${z[3]}C${z[2]} ${z[1]} ${z[0]}Z`); b.p.style.opacity = .92; });
  }
  requestAnimationFrame(lines);
}

// ---- One step after the other
function team(role, task = "") { all(".team li").forEach((li) => { const k = li.dataset.k, on = k === role; li.className = on ? "on" : run.used.has(k) ? "done" : ""; $("em", li).textContent = on ? "Working" : run.used.has(k) ? "Done" : "Waiting"; $("span", li).textContent = on && task ? task : TEAM[k][1]; }); if (role) run.used.add(role); }
function says(text) { const n = $(".says"); n.innerHTML = safe(text).replace(/\b(Scout|Readers?|Critic|Writer)\b/g, "<b>$1</b>"); if (!run.quiet && !calm) n.animate([{ opacity: 0, transform: "translateY(8px)" }, { opacity: 1, transform: "none" }], { duration: 340, easing: "ease-out" }); }
const foot = () => { $(".foot").textContent = `${run.log.length} steps so far.${run.live ? ` ${run.requests} AI requests used.` : ""}`; };
const shortPath = (url) => { const p = pathOf(url); return p === "/" ? "the home page" : p.length > 30 ? `…${p.slice(-28)}` : p; }, many = (n) => `${n} ${n === 1 ? "website" : "websites"}`;

function lead(e) {
  says(e.say); bands.forEach((b) => b.p.remove()); bands = [];
  if (e.next === "scout") { team("scout", "Searching"); show([{ k: "scout", role: "scout", name: "Scout", what: "is searching", spot: SPOT.one[0], html: `<div class="serp"><div class="ask">${ICON.scout}${safe(e.search_for)}</div></div>` }]); work("scout", ["scout"]); }
  else if (e.next === "readers") { team("reader", `Reading ${many(e.shops.length)}`); show(e.shops.map((s, i) => ({ k: `r-${s}`, role: "reader", name: `Reader ${i + 1}`, what: s, cls: e.shops.length === 1 ? "wide" : "", spot: SPOT[`reader${e.shops.length}`][i], html: SHOPS[s]?.broken ? shopPage("x/") : shopPage(`${s}/`) }))); work("reader", e.shops.map((s) => `r-${s}`)); }
  else if (e.next === "critic") { team("critic", `Checking ${many(e.shops.length)}`); show([{ k: "critic", role: "critic", name: "Critic", what: e.shops[0], cls: "wide", spot: SPOT.pair[0], html: shopPage(`${e.shops[0]}/`) }, { k: "result", role: "critic", name: "Critic", what: "the result", cls: "rest", spot: SPOT.pair[1], html: `<ul class="verdicts">${e.shops.map((s) => `<li data-k="${safe(s)}"><i class="t"></i><div><b>${safe(name(s))}</b><span>Checking</span></div></li>`).join("")}</ul>` }]); work("critic", ["critic"]); }
  else if (e.next === "writer") { team("writer", `Writing ${e.shops.length} ${e.shops.length === 1 ? "email" : "emails"}`); show(e.shops.slice(0, 3).map((s, i) => ({ k: `m-${s}`, role: "writer", name: "Writer", what: `email ${i + 1} of ${e.shops.length}, ${name(s)}`, cls: i ? (i === 1 ? "near" : "far") : "", spot: SPOT.stack[i], html: '<div class="mail"></div>' }))); work("writer", [`m-${e.shops[0]}`]); }
  else { team(""); show([]); clearLines(); }
}
async function scout(e) {
  const fresh = new Set(e.new); change("scout", { what: e.new.length ? `found ${e.new.length} new ${e.new.length === 1 ? "page" : "pages"}` : "found nothing new", cls: "ok", html: `<div class="serp"><div class="ask">${ICON.scout}${safe(e.searched)}</div>${e.found.map((p) => `<article class="${fresh.has(p.url) ? "new" : ""}"><small>${safe(p.url)}</small><a>${safe(p.name)}</a>${safe(p.text)}</article>`).join("") || '<p class="none">Nothing new was found.</p>'}</div>` });
  all(".serp article").forEach((n, i) => appear(n, i * 110, "translateY(14px)")); await wait(2700);
}
async function readers(list) {
  for (const e of list) {
    const f = firm(e.shop); f.facts = [...e.facts].sort((a, b) => (b.kind === "fits") - (a.kind === "fits")); const p = fit(f) ?? f.facts[0], url = p?.url ?? e.opened.at(-1), k = `r-${e.shop}`;
    if (e.problem) change(k, { html: shopPage("x/"), what: "does not answer", cls: "bad" }); else { const n = change(k, { html: shopPage(url, p ? [{ ...p, id: "1" }] : []), what: url, cls: p && fit(f) ? "ok" : "rest" }); if (n) { light(n); if (!big()) n.style.zIndex = 20 + run.log.length + list.indexOf(e); } companies(); await wait(420); if (n && fit(f)) band($("mark", n), e.shop); } companies(); await wait(1250);
  }
  await wait(900);
}
async function critic(list) {
  for (const e of list) {
    firm(e.shop).verdict = e; const li = $(`.verdicts li[data-k="${CSS.escape(e.shop)}"]`), bad = e.verdict !== "take";
    if (e.sentence || list.length > 1 || e.verdict === "take") { const url = e.url || `${e.shop}/`, n = change("critic", { what: url, html: e.kind === "broken" ? shopPage("x/") : shopPage(url, e.sentence ? [{ url, sentence: e.sentence, id: "c", bad: e.verdict === "drop" }] : []) }); if (n) { n.classList.toggle("bad", bad); n.classList.toggle("ok", !bad); light(n); } }
    await wait(e.sentence ? 1100 : 450); if (li) { li.className = e.verdict === "ask" ? "askyou" : e.verdict; $(".t", li).innerHTML = { take: OK, drop: NO, ask: WHAT }[e.verdict]; $("span", li).textContent = e.why; } companies(); await wait(e.sentence ? 1000 : 450);
  }
  change("result", { cls: "ok" }); await wait(700);
}
const mailText = (body) => body.split(/\n\s*\n/).map((p) => `<p>${safe(p).split(/(?<=\s)/).map((w) => `<span class="w">${w.replace(/\[(\d+)\]/g, "<sup>$1</sup>")}</span>`).join("")}</p>`).join("");
async function writers(list) {
  list.forEach((e) => { firm(e.shop).email = { subject: e.subject, body: e.body }; firm(e.shop).facts = e.facts; change(`m-${e.shop}`, { cls: "ok", html: `<div class="mail"><div class="to">To <b>${safe(name(e.shop))}</b><br>Subject <b>${safe(e.subject)}</b></div>${mailText(e.body)}</div>` }); }); companies();
  const front = [...open.values()].find((n) => !n.matches(".near,.far")), words = front ? all(".w", front) : []; [...open.values()].filter((n) => n !== front).forEach((n) => all(".w", n).forEach((w) => w.classList.add("on")));
  for (const w of words) { w.classList.add("on"); await wait(38); } await wait(900);
}
async function play(list) {
  if (run.web === "real") list.forEach(learn); run.log.push(...list); foot(); const who = list[0].who;
  if (run.quiet) { list.forEach((e) => { if (e.who === "reader") firm(e.shop).facts = [...e.facts].sort((a, b) => (b.kind === "fits") - (a.kind === "fits")); if (e.who === "critic") firm(e.shop).verdict = e; if (e.who === "writer") { firm(e.shop).email = { subject: e.subject, body: e.body }; firm(e.shop).facts = e.facts; } if (e.who === "lead" && ROLE[e.next]) run.used.add(ROLE[e.next]); }); return; }
  if (who === "lead") { lead(list[0]); await wait(run.live ? 900 : 1900); } else if (who === "scout") await scout(list[0]); else if (who === "reader") await readers(list); else if (who === "critic") await critic(list); else if (who === "writer") await writers(list);
}

// ---- The end: a person decides
function atTheEnd() {
  run.over = true; tasks.forEach((t) => t.g.remove()); tasks = []; bands.forEach((b) => b.p.remove()); bands = []; team(""); const ready = Object.values(run.firms).filter((f) => f.email);
  if (!ready.length) { companies(); return; } run.waiting = true; says(ready.length >= run.want ? "The work is done. I stop here and wait for your yes." : `I found ${ready.length} of ${run.want}. I stop here and wait for your yes.`); select(ready[0].shop);
}
function select(shop) {
  const f = run.firms[shop]; if (!f) return; run.selected = shop; companies(); if (!f.email) return proof(shop, true);
  show([{ k: `e-${shop}`, role: "writer", name: "Email", what: `to ${name(shop)}`, cls: "ok", spot: SPOT.one[0], html: `<div class="edit"><label for="subject">Subject</label><input id="subject" maxlength="150" ${run.saved ? "readonly" : ""}><label for="text">You can change every word</label><textarea id="text" maxlength="3000" ${run.saved ? "readonly" : ""}></textarea><ol aria-label="Proof">${f.facts.map((x, i) => `<li><button type="button" data-proof="${safe(shop)}" data-n="${i}"><i class="nr">${i + 1}</i><span>${safe(x.claim)}</span></button></li>`).join("")}</ol></div>` }]);
  const n = open.get(`e-${shop}`); $("#subject", n).value = f.email.subject; $("#text", n).value = f.email.body; n.oninput = () => { f.email = { subject: $("#subject", n).value, body: $("#text", n).value }; };
}
function proof(shop, why, n = 0) {
  const f = run.firms[shop], v = f?.verdict, d = $("#proof"), text = $("#proof form p"); let marks = [], url = `${shop}/`, words = "";
  if (why && v) { words = v.why; if (v.sentence) { url = v.url; marks = [{ url, sentence: v.sentence, id: "p", bad: v.verdict === "drop" }]; } if (v.second_sentence) words += `. The other sentence: “${v.second_sentence}”`; if (v.kind === "broken") url = "x/"; } else if (f?.facts[n]) { const x = f.facts[n]; url = x.url; marks = [{ ...x, id: "p" }]; words = `${x.claim}. Code has found this sentence on ${x.url}`; }
  $(".site", d).innerHTML = shopPage(url, marks); text.textContent = words; if (!d.open) d.showModal(); light(d);
}
$(".found").addEventListener("click", (e) => { const o = e.target.closest("[data-open]"), p = e.target.closest("[data-pick]"), q = e.target.closest("[data-proof]"); if (p) { const f = run.firms[p.dataset.pick]; f.pick = !f.pick; companies(); $(`[data-pick="${CSS.escape(f.shop)}"]`)?.focus(); } else if (q) proof(q.dataset.proof, !!q.dataset.why); else if (o) { if (run.waiting) select(o.dataset.open); else proof(o.dataset.open, false); } });
room.addEventListener("click", (e) => { const q = e.target.closest("[data-proof]"); if (q) proof(q.dataset.proof, false, Number(q.dataset.n)); });
$("#yes").addEventListener("click", async () => {
  const chosen = Object.values(run.firms).filter((f) => f.pick && f.email), button = $("#yes"); button.disabled = true;
  if (run.live) { button.textContent = "Saving"; const r = await call(`/api/runs/${run.id}/approve`, { shops: chosen.map((f) => f.shop), emails: Object.fromEntries(chosen.map((f) => [f.shop, f.email])) }); if (r.error || r.trouble) { companies(); return trouble(r.error ?? r.trouble); } run.where = r.where; sessionStorage.removeItem("run"); }
  finished(chosen);
});
function finished(chosen) {
  run.saved = true; run.selected = ""; chosen.forEach((f) => { f.saved = true; }); says(`Thank you. ${chosen.length === 1 ? "One company is" : `${chosen.length} companies are`} saved.`); companies();
  show([{ k: "saved", role: "writer", name: "Saved", what: run.live ? run.where : "in this recorded run", cls: "ok", spot: SPOT.one[0], html: `<div class="table"><h4>${chosen.length === 1 ? "One company" : `${chosen.length} companies`}, each with its proof</h4><table><thead><tr><th>Company</th><th>Why</th><th>Email</th></tr></thead><tbody>${chosen.map((f) => `<tr><th>${safe(name(f.shop))}</th><td>${safe(fit(f)?.claim)}</td><td>${safe(f.email.subject)}</td></tr>`).join("")}</tbody></table></div>` }]);
}

// ---- Recorded and live
async function call(url, data) { try { const r = await fetch(url, data === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) }), j = await r.json(); return r.ok ? j : { error: j.message ?? "That did not work. Please try again.", reason: j.reason, status: r.status }; } catch { return { error: "No connection. Nothing is lost." }; } }
let retry = null; function trouble(text, again) { $(".trouble").hidden = !text; $(".trouble span").textContent = text ?? ""; $(".trouble button").textContent = again ? "Try again" : "Close"; retry = again ?? null; }
$(".trouble button").addEventListener("click", () => { const again = retry; trouble(""); again?.(); });
function fresh(goal, want, more) { session += 1; run = { goal, want, log: [], firms: {}, used: new Set(), requests: 0, ...more }; clearLines(); show([]); trouble(""); const h = $("h1"); h.textContent = goal; h.classList.toggle("long", goal.length > 75); body.classList.toggle("islive", !!run.live); $(".kind span").textContent = run.live ? "Live run" : "Recorded run"; $(".demo").textContent = run.web === "real" ? "On the real internet. Please check every email yourself" : "Demo with 14 invented shops, not the real internet"; $("#live").textContent = run.live ? "New goal" : "Run it live"; held = false; $("#hold").textContent = "Pause"; says(""); team(""); companies(); foot(); }
const groups = (log) => log.reduce((g, e) => { const l = g.at(-1); if (l && e.who !== "lead" && l[0].who === e.who) l.push(e); else g.push([e]); return g; }, []);
const guard = async (job) => { try { await job(); } catch (e) { if (!(e instanceof Stopped)) throw e; } };
async function recorded() { const x = await call("example.json"); if (x.error) return trouble(x.error, recorded); fresh(x.goal, x.want, {}); await guard(async () => { await wait(500); for (const g of groups(x.log)) await play(g); atTheEnd(); }); }
async function goOn() {
  const me = session; trouble("");
  await guard(async () => { for (;;) { const slow = setTimeout(() => { if (me === session) $(".foot").textContent = "The free AI needs a short break. The team goes on by itself."; }, 9000), r = await call(`/api/runs/${run.id}/next?seen=${run.log.length}`, {}); clearTimeout(slow); if (me !== session) return; if (r.reason === "busy") { await wait(1500); continue; } if (r.reason === "gone") { sessionStorage.removeItem("run"); return trouble(r.error); } if (r.error) return trouble(r.error, goOn); run.requests = r.requests; for (const g of groups(r.log)) await play(g); if (r.waiting) return atTheEnd(); if (r.done) { sessionStorage.removeItem("run"); return atTheEnd(); } } });
}
async function resume(id) { const r = await call(`/api/runs/${id}`); if (r.error) { sessionStorage.removeItem("run"); return false; } fresh(r.goal, r.want, { live: true, id, web: r.web, requests: r.requests, quiet: true }); for (const g of groups(r.log)) await play(g); run.quiet = false; const l = r.log.findLast((e) => e.who === "lead"); if (l) { if (r.waiting) says(l.say); else lead(l); } companies(); foot(); if (r.waiting) atTheEnd(); else goOn(); return true; }

const start = $("#start"); let info = {};
const TRIES = {
  demo: [["Find 3 online shops that are hiring for customer support.", 3], ["Find 2 shops that need help answering their customers.", 2], ["Find 1 shop that answers its customers too slowly.", 1]],
  real: [["Find 2 online shoe shops that are hiring for customer service.", 2], ["Find 2 online furniture shops that are hiring for customer service.", 2], ["Find 2 dental clinics in London that are hiring a receptionist.", 2]] };
const chosen = () => $("[name=web]:checked", start).value;
function where(web, fill) {
  $(`[name=web][value=${web}]`, start).checked = true; $(".world", start).hidden = web === "real"; $(".sells", start).hidden = web !== "real";
  $(".tries").innerHTML = TRIES[web].map(([g], i) => `<button type="button" data-try="${i}">${g}</button>`).join(""); if (fill) [$("#goal").value, $("#want").value] = TRIES[web][0];
  const left = web === "real" ? info.real_left : info.left; $("[type=submit]", start).disabled = !info.live || !left;
  $(".note", start).textContent = !info.live ? "Live runs are not possible here. The free AI plan does not cover every country, or no key is set. The recorded run shows the same team." : !left ? (web === "real" ? "The runs on the real internet are used up for today. The invented shops still work." : "The live runs for today are used up. Please come back tomorrow.") : `${web === "real" ? "Only pages that everybody can read. No email is sent." : `The team works for a client who sells ${info.sells}.`} You have ${left} live ${left === 1 ? "run" : "runs"} left today, and one takes ${web === "real" ? "one to three minutes" : "about a minute"}.`;
}
$("#live").addEventListener("click", async () => {
  info = { ...info, ...(await call("/api/start")), shops: 0 }; $(".where", start).hidden = !info.has_search; $("#sells").value ||= info.sells;
  $(".world ul").innerHTML = Object.values(SHOPS).filter((s) => !s.real).map((s) => `<li><img src="img/${s.photo}.webp" alt="">${safe(s.name)}</li>`).join("");
  const web = run.live ? run.web ?? "demo" : info.real_left ? "real" : "demo"; where(web, !run.live); if (run.live) { $("#goal").value = run.goal; $("#want").value = run.want; } start.showModal(); start.scrollTop = 0;
});
$(".where").addEventListener("change", () => where(chosen(), true));
$(".tries").addEventListener("click", (e) => { const b = e.target.closest("[data-try]"); if (b) [$("#goal").value, $("#want").value] = TRIES[chosen()][b.dataset.try]; });
$("#want").addEventListener("change", (e) => { const n = Number(e.target.value), t = $("#goal"); t.value = t.value.replace(/\b[1-3]\b/, n).replace(/\b((?:\w+ ){0,2})shops? (that|which) (are|is)\b/, (_, o, w) => `${o}${n === 1 ? "shop" : "shops"} ${w} ${n === 1 ? "is" : "are"}`); });
$(".plain", start).addEventListener("click", () => start.close());
$("form", start).addEventListener("submit", async (e) => { e.preventDefault(); const goal = $("#goal").value.trim(), want = Number($("#want").value), web = chosen(), sells = web === "real" ? $("#sells").value.trim() : "", b = $("[type=submit]", start); b.disabled = true; const r = await call("/api/runs", { goal, want, web, sells }); b.disabled = false; if (r.error) { $(".note", start).textContent = r.error; return; } start.close(); fresh(goal, want, { live: true, id: r.id, web }); sessionStorage.setItem("run", r.id); goOn(); });
$("#hold").addEventListener("click", (e) => { held = !held; e.currentTarget.textContent = held ? "Go on" : "Pause"; });
$("#history").addEventListener("click", () => { const line = { lead: (e) => `${safe(e.say)}${e.sign ? `<br><small>What counts as a proof: ${safe(e.sign)}</small>` : ""}<br><small>Next: ${e.next}${e.search_for ? `, “${safe(e.search_for)}”` : ""}${e.shops?.length ? `, ${e.shops.map((s) => safe(name(s))).join(", ")}` : ""}${e.rule ? ". This step is a fixed rule, no AI" : ""}${e.corrected ? ". Corrected by code" : ""}</small>`, scout: (e) => `Searched “${safe(e.searched)}”<br><small>${e.new.length ? `New: ${e.new.map(safe).join(", ")}` : "Nothing new"}</small>`, reader: (e) => `${safe(name(e.shop))}<br><small>${e.problem ? safe(e.problem) : `Opened ${e.opened.map((u) => safe(pathOf(u))).join(", ")}`}</small>${e.facts.map((f) => `<q>${safe(f.sentence)}</q>`).join("")}${e.thrown_away.map((f) => `<small>Thrown away, not on the page: ${safe(f.sentence)}</small>`).join("")}`, critic: (e) => `${safe(name(e.shop))}: ${{ take: "stays", drop: "out", ask: "unclear" }[e.verdict]}<br><small>${safe(e.why)}</small>${e.sentence ? `<q>${safe(e.sentence)}</q>` : ""}`, writer: (e) => `Email to ${safe(name(e.shop))}<br><small>${safe(e.subject)}${e.by === "Code" ? ". Written by code, because the check refused the AI twice" : ""}</small>` }; $("#steps ol").innerHTML = run.log.map((e) => `<li class="${e.who}-row"><b>${{ lead: "Lead", scout: "Scout", reader: "Reader", critic: "Critic", writer: "Writer", you: "You" }[e.who]}</b><div>${line[e.who]?.(e) ?? ""}</div></li>`).join("") || "<li>Nothing yet</li>"; $("#steps").showModal(); });
addEventListener("resize", () => { for (const n of open.values()) if (big()) n.style.transform ||= "rotateY(0deg)"; });

(async () => { info = await call("/api/start"); if (info.error) return trouble(info.error, () => location.reload()); SHOPS = info.shops; requestAnimationFrame(lines); const old = sessionStorage.getItem("run"); if (!(old && await resume(old))) recorded(); })();
window.footnote = { get run() { return run; } };
}
