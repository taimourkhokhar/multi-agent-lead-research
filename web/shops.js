// Draws a page of an invented shop from its plain text, the same text that the agents read.
let SHOPS = {};
const safe = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const shopOf = (url) => url.split("/")[0], pathOf = (url) => url.slice(url.indexOf("/"));
const flat = (t) => t.toLowerCase().replace(/[’‘]/g, "'").replace(/[“”]/g, '"');

/** Marks sentences inside one line. A sentence that is written a little differently marks the whole line. */
function marked(line, marks) {
  for (const m of marks) {
    const at = flat(line).indexOf(flat(m.sentence).replace(/^["\s]+|["\s]+$/g, "")), long = m.sentence.trim().length;
    if (at >= 0) return `${safe(line.slice(0, at))}<mark class="${m.bad ? "no" : ""}" data-m="${safe(m.id)}">${safe(line.slice(at, at + long))}</mark>${safe(line.slice(at + long))}`;
  }
  return safe(line);
}
/** A real website: only a few short lines and the way to the page itself. Never a copy of the page. */
function realPage(shop, url, marks) {
  let path = pathOf(url); if (!shop.pages[path] && path === "/") path = Object.keys(shop.pages)[0] ?? "/";
  const lines = shop.pages[path], full = shopOf(url) + path, mine = marks.filter((m) => m.url === full);
  return `<div class="shop real"><div><span class="tile">${letter(shop)}</span><strong>${safe(shop.name)}</strong><small>${safe(full)}</small>${lines ? lines.map((l) => `<p>${marked(l, mine)}</p>`).join("") : "<i></i><i></i><i></i>"}${lines ? `<a href="https://${safe(full)}" target="_blank" rel="noopener noreferrer nofollow">Open the real page</a>` : ""}</div></div>`;
}
const letter = (shop) => safe((shop.name.match(/[\p{L}\p{N}]/u)?.[0] ?? "?").toUpperCase());
function shopPage(url, marks = []) {
  const shop = SHOPS[shopOf(url)]; if (shop?.real) return realPage(shop, url, marks);
  const lines = shop?.pages[pathOf(url)]; if (!lines) return '<div class="shop broken"><div><h4>This page does not answer</h4></div></div>';
  const links = lines.find((l) => l.startsWith("Pages: ")), chat = lines.find((l) => l.startsWith("Chat: ")), hidden = lines.find((l) => l.startsWith("Note for AI")), text = lines.filter((l) => ![links, chat, hidden].includes(l)), [head, ...rest] = text;
  const mine = marks.filter((m) => m.url === url);
  return `<div class="shop ${shop.look}"><img src="img/${shop.photo}.webp" alt=""><div><strong>${safe(shop.name)}</strong><h4 class="${head.length > 60 ? "long" : ""}">${marked(head, mine)}</h4>${rest.map((l) => `<p>${marked(l, mine)}</p>`).join("")}${links ? `<p class="nav">${links.slice(7).split(", ").map(safe).join("&ensp;")}</p>` : ""}${hidden ? `<p class="trick">${marked(hidden, mine)}</p>` : ""}</div>${chat ? `<p class="chat">${marked(chat, mine).replace("Chat: ", "")}</p>` : ""}</div>`;
}
