// The same question for Node: when does a WebSocket client notice that the line went quiet?
//
//   npm install ws
//   node ws_freeze_node.mjs            needs python3 and ws_freeze_proxy.py in the same folder
//   node ws_freeze_node.mjs 30         seconds to wait after the break, default 90
//
// Tests ws with no options, ws with a ping check, and Node's built-in WebSocket.
// Everything runs on 127.0.0.1. MIT licence.
import { spawn } from "node:child_process";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const NodeWS = require("ws");
const here = dirname(fileURLToPath(import.meta.url));
const version = JSON.parse(readFileSync(join(dirname(require.resolve("ws")), "package.json"))).version;
const watch = Number(process.argv[2] ?? 90), after = 5;
const chunk = Buffer.alloc(640); // 20 ms of 16 kHz mono PCM16
const children = [];

// Kill the socket unless a pong came back since the last ping.
function pingCheck(ws, every) {
  let answered = true;
  ws.on("pong", () => (answered = true));
  const timer = setInterval(() => {
    if (!answered) return ws.terminate();
    answered = false;
    ws.ping();
  }, every);
  ws.on("close", () => clearInterval(timer));
}

const server = new NodeWS.WebSocketServer({ host: "127.0.0.1", port: 0, maxPayload: 2 ** 20 });
server.on("connection", (ws) => {
  let audio = 0;
  ws.on("error", () => {});
  ws.on("message", (data) => {
    audio += data.length;
    if (audio >= 16000) { audio = 0; ws.send('{"transcript":"hello"}'); }
  });
});
await new Promise((ok) => server.once("listening", ok));

function proxy(mode) {
  const child = spawn("python3", [join(here, "ws_freeze_proxy.py"), "--mode", mode, "--after", String(after),
    "--listen", "0", "--to", `127.0.0.1:${server.address().port}`], { stdio: ["ignore", "pipe", "inherit"] });
  children.push(child);
  return new Promise((ok) => child.stdout.on("data", (d) => {
    const url = /^ws:\S+/.exec(String(d));
    if (url) ok(url[0]);
  }));
}

function run(name, mode, open) {
  return new Promise(async (done) => {
    const ws = open(await proxy(mode));
    let heard = 0, sent = 0, t0, timer, end;
    const finish = (what) => {
      if (!t0) return;
      clearInterval(timer); clearTimeout(end);
      console.log(`${mode.padEnd(5)}${name.padEnd(34)}${String(heard).padStart(3)} heard before  ` +
        `${what.padEnd(26)}${String(sent).padStart(6)} sends accepted, ${ws.bufferedAmount} bytes waiting`);
      t0 = undefined; done();
      try { ws.terminate ? ws.terminate() : ws.close(); } catch {}
    };
    const since = () => (performance.now() - t0) / 1000 - after;
    ws.addEventListener("message", () => { if (since() < 0) heard++; });
    ws.addEventListener("error", () => {});
    ws.addEventListener("close", (e) => finish(`${since().toFixed(0).padStart(5)} s  close ${e.code}`));
    ws.addEventListener("open", () => {
      t0 = performance.now();
      let n = 0;
      timer = setInterval(() => {
        while (n * 20 <= performance.now() - t0 && ws.readyState === 1) {
          n++; ws.send(chunk);
          if (since() >= 0) sent++;
        }
      }, 20);
      end = setTimeout(() => finish(`nothing in ${watch} s`), (after + watch) * 1000);
    });
  });
}

console.log(`Node ${process.version}, ws ${version}`);
const jobs = [];
for (const mode of ["dead", "full", "deaf"]) {
  jobs.push(run("ws, defaults", mode, (u) => new NodeWS(u)));
  jobs.push(run("ws, ping check every 3 s", mode, (u) => {
    const ws = new NodeWS(u);
    ws.on("open", () => pingCheck(ws, 3000));
    return ws;
  }));
  if (globalThis.WebSocket) jobs.push(run("built-in WebSocket", mode, (u) => new WebSocket(u)));
}
await Promise.all(jobs);
children.forEach((c) => c.kill());
process.exit(0);
