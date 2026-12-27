// node pictures.mjs <folder> <number of tests> : photographs the real app and builds the pictures for Upwork and Fiverr.
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const [folder, tests, only] = process.argv.slice(2), HERE = path.dirname(fileURLToPath(import.meta.url)), PORT = 9344, APP = "http://127.0.0.1:8012";
const shots = path.join(HERE, "shots"); fs.mkdirSync(shots, { recursive: true }); fs.mkdirSync(folder, { recursive: true });
const chrome = ["C:/Program Files/Google/Chrome/Application/chrome.exe", "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"].find(fs.existsSync);
const browser = spawn(chrome, ["--headless=new", `--remote-debugging-port=${PORT}`, `--user-data-dir=${fs.mkdtempSync(path.join(process.env.TEMP, "footnote-pictures-"))}`, "--no-first-run", "--hide-scrollbars", "--enable-gpu", "--use-angle=d3d11", "--ignore-gpu-blocklist", "about:blank"], { stdio: "ignore" });
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
let page; for (let i = 0; i < 60 && !page; i += 1) { await wait(250); page = (await fetch(`http://127.0.0.1:${PORT}/json`).then((r) => r.json(), () => [])).find((p) => p.type === "page"); }
const socket = new WebSocket(page.webSocketDebuggerUrl); await new Promise((done) => { socket.onopen = done; });
let id = 0; const open = {}; socket.onmessage = ({ data }) => { const m = JSON.parse(data); if (m.id) open[m.id](m.result ?? m); };
const send = (method, params = {}) => new Promise((done) => { open[++id] = done; socket.send(JSON.stringify({ id, method, params })); });
const run = async (code) => { const r = await send("Runtime.evaluate", { expression: `(async()=>{const $=s=>document.querySelector(s),w=ms=>new Promise(r=>setTimeout(r,ms));${code}})()`, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description); return r.result.value; };
const size = (width, height, deviceScaleFactor, mobile = false) => send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor, mobile });
const go = async (url, ms = 2500) => { await send("Page.navigate", { url }); await wait(ms); };
const photo = async (file, clip) => { const r = await send("Page.captureScreenshot", { format: "png", clip: clip && { ...clip, scale: 1 } }); fs.writeFileSync(file, Buffer.from(r.data, "base64")); };
const place = (selector, extra = "") => run(`const b=$('${selector}').getBoundingClientRect();return {x:b.left,y:b.top+scrollY,width:b.width,height:b.height${extra}}`);
await send("Page.enable");

if (only !== "layout") {
  await size(1440, 860, 2); await go(APP, 1500);
  const until = (test) => run(`while(!(${test}))await w(120)`), log = (who, n) => `window.footnote?.run.log?.filter(e=>e.who==="${who}").length>=${n}`;
  await until(log("reader", 3)); await run("await w(4300)"); await photo(path.join(shots, "readers.png"));
  await until(log("critic", 3)); await run("await w(6200)"); await photo(path.join(shots, "critic.png"));
  await until("footnote.run.waiting"); await run("await w(1200);$('.firms li[data-k] .p').click();await w(1200)"); await photo(path.join(shots, "proof.png"));
}

for (let n = 1; n <= 5; n += 1) for (const [name, wide, width, height] of [["upwork", "", 1000, 750], ["fiverr", "&wide=1", 1280, 769]]) {
  if (name === "fiverr" && n > 3) continue;
  await size(width, height, name === "upwork" ? 2 : 1); await go(`${APP}/studio/pictures.html?n=${n}&tests=${tests}${wide}`, 1500);
  await run("await document.fonts.ready;await Promise.all([...document.images].map(i=>i.decode().catch(()=>{})))"); await photo(path.join(folder, `${name}-${n}.png`));
}
console.log("done"); socket.close(); browser.kill(); setTimeout(() => process.exit(0), 300);
