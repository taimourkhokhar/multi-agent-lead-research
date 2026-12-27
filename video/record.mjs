// node record.mjs story <folder> [every] : films one take, one picture for each frame. With "every" 15 it keeps only two small pictures a second, to look at the cut.
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const [take, folder, every = "1"] = process.argv.slice(2), FPS = 30, STEP = Number(every), port = take === "story" ? 9341 : 9342;
const chrome = ["C:/Program Files/Google/Chrome/Application/chrome.exe", "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"].find(fs.existsSync);
fs.mkdirSync(folder, { recursive: true }); fs.rmSync(path.resolve(folder, "..", `browser-${take}`), { recursive: true, force: true }); // a new visitor for every take
const browser = spawn(chrome, ["--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${path.resolve(folder, "..", `browser-${take}`)}`, "--no-first-run", "--hide-scrollbars", "--enable-gpu", "--use-angle=d3d11", "--ignore-gpu-blocklist", "--disable-extensions", "about:blank"], { stdio: "ignore" });
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
let pages; for (let i = 0; i < 60 && !pages?.length; i += 1) { await wait(250); pages = await fetch(`http://127.0.0.1:${port}/json`).then((r) => r.json(), () => []); }
const socket = new WebSocket(pages.find((page) => page.type === "page").webSocketDebuggerUrl); await new Promise((done) => { socket.onopen = done; });
const waiting = {}; let id = 0;
socket.onmessage = ({ data }) => { const message = JSON.parse(data); if (message.id) waiting[message.id]?.(message.result ?? message); if (message.method === "Runtime.exceptionThrown") console.log("PAGE ERROR", message.params.exceptionDetails.exception?.description); };
const send = (method, params = {}) => new Promise((done) => { waiting[++id] = done; socket.send(JSON.stringify({ id, method, params })); });
const run = async (expression) => { const answer = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true }); if (answer.exceptionDetails) throw new Error(answer.exceptionDetails.exception?.description); return answer.result?.value; };

await send("Page.enable"); await send("Runtime.enable");
await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 810, deviceScaleFactor: 4 / 3, mobile: false });
await send("Page.addScriptToEvaluateOnNewDocument", { source: fs.readFileSync(new URL("clock.js", import.meta.url), "utf8") });
await send("Page.navigate", { url: `http://127.0.0.1:8012/studio/studio.html?take=${take}` }); await wait(2500);
// Two steps of the clock for each picture: the springs move evenly, and the page never thinks the computer is slow.
let count = 0, state;
do {
  while (await run("window.__waiting()")) await wait(60);
  await run(`window.__tick(${500 / FPS})`);
  while (await run("window.__waiting()")) await wait(20);
  state = await run(`window.__tick(${500 / FPS}).then(()=>({filming:!!window.filming,finished:!!window.finished,failed:window.failed}))`);
  if (state.filming && count % STEP === 0) {
    const picture = await send("Page.captureScreenshot", { format: "jpeg", quality: STEP > 1 ? 70 : 93, optimizeForSpeed: true });
    fs.writeFileSync(path.join(folder, `${take}-${String(count).padStart(5, "0")}.jpg`), Buffer.from(picture.data, "base64")); count += 1;
    if (count % 150 === 0) console.log(`${take}: ${count / FPS} seconds`);
  } else if (state.filming) count += 1; else await send("Page.captureScreenshot", { format: "jpeg", quality: 10, clip: { x: 0, y: 0, width: 1440, height: 810, scale: 0.05 } }); // keeps the page drawing
} while (!state.finished && !state.failed && count < 3000);
fs.writeFileSync(path.join(folder, `${take}.json`), JSON.stringify(await run("window.marks")));
console.log(state.failed ? `FAILED ${state.failed}` : `${take}: ${count} pictures, ${(count / FPS).toFixed(1)} seconds`);
socket.close(); browser.kill(); setTimeout(() => process.exit(0), 300);
