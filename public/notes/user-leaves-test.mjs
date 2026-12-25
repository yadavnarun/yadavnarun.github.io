// What keeps running on a Node server when the user closes the chat?
//
//   node user-leaves-test.mjs        Node 20 or newer, no packages, about 10 seconds
//
// Same test as user-leaves-test.py: a client opens the endpoint and hangs up in the middle
// of (1) a 10 step job, (2) a refund tool that writes twice, (3) an LLM answer of 40 words.
// Every case runs 5 times. The LLM is fake and local, the refund is an array entry.
import http from "node:http";
import net from "node:net";
import { Readable } from "node:stream";
import { pipeline } from "node:stream/promises";
import { setTimeout as sleep } from "node:timers/promises";

const [REPEATS, STEPS, WORDS] = [5, 10, 40];
const log = {};
const note = (run, what) => (log[run] ??= []).push([performance.now(), what]);
const count = (run, what, since = 0) => (log[run] ?? []).filter(([t, w]) => w === what && t > since).length;

const llm = http.createServer(async (req, res) => {
  const run = new URL(req.url, "http://x").searchParams.get("run");
  let gone = false;
  res.on("close", () => (gone = true));
  for (let i = 0; i < WORDS && !gone; i++) {
    res.write(`word${i} `);
    note(run, "word");
    await sleep(50);
  }
  if (gone) note(run, "llm saw hang-up");
  res.end();
});

async function refund(run) {
  note(run, "paid");
  await sleep(400);
  note(run, "recorded");
}

// The signal is checked between steps and handed to the LLM call, never to the refund.
async function* agent(run, job, signal) {
  if (job === "steps") {
    for (let i = 0; i < STEPS; i++) {
      signal?.throwIfAborted();
      note(run, "step");
      await sleep(100);
      yield `step ${i}\n`;
    }
  } else if (job === "tool") {
    yield "refunding\n";
    await refund(run);
    yield "refunded\n";
    signal?.throwIfAborted();
    note(run, "next tool");
    yield "emailed\n";
  } else {
    const answer = await fetch(`http://127.0.0.1:${llm.address().port}/?run=${run}`, { signal });
    for await (const bytes of answer.body) yield Buffer.from(bytes).toString();
  }
}

const endpoints = {
  // the usual loop
  async write(run, job, res) {
    for await (const text of agent(run, job)) res.write(text);
    res.end();
  },
  async json(run, job, res) {
    let answer = "";
    for await (const text of agent(run, job)) answer += text;
    res.end(JSON.stringify({ answer }));
  },
  async pipeline(run, job, res) {
    await pipeline(Readable.from(agent(run, job)), res);
  },
  async signal(run, job, res) {
    const left = new AbortController();
    res.on("close", () => left.abort());
    for await (const text of agent(run, job, left.signal)) res.write(text);
    res.end();
  },
};

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://x");
  const [run, job] = [url.searchParams.get("run"), url.searchParams.get("job")];
  endpoints[url.pathname.slice(1)](run, job, res).catch(() => {}); // an abort ends up here
});

const leaveAt = { steps: ["step", 3], tool: ["paid", 1], llm: ["word", 5] };

async function visit(name, job, i) {
  const run = `${name}-${job}-${i}`;
  const socket = net.connect(server.address().port, "127.0.0.1");
  socket.write(`GET /${name}?run=${run}&job=${job} HTTP/1.1\r\nhost: x\r\n\r\n`);
  socket.resume();
  const [what, n] = leaveAt[job];
  for (let wait = 0; count(run, what) < n && wait < 1000; wait++) await sleep(10);
  await sleep(30);
  socket.destroy();
  return [run, performance.now()];
}

const spread = (v) => (Math.min(...v) === Math.max(...v) ? `${v[0]}` : `${Math.min(...v)}-${Math.max(...v)}`);
const tally = (v) => [...new Set(v)].join(" / ");

for (const s of [llm, server]) await new Promise((ok) => s.listen(0, "127.0.0.1", ok));
console.log(`Node ${process.version}, ${REPEATS} runs per cell\n`);
console.log("endpoint".padEnd(34) + "steps after leaving".padEnd(21) + "refund tool".padEnd(17) + `LLM words of ${WORDS}`);
const names = { write: "res.write in a loop", json: "JSON endpoint", pipeline: "stream.pipeline",
                signal: "res.write + AbortSignal on close" };
for (const name in names) {
  const visits = {};
  for (const job in leaveAt) visits[job] = Array.from({ length: REPEATS }, (_, i) => visit(name, job, i));
  for (const job in visits) visits[job] = await Promise.all(visits[job]);
  await sleep(2300);
  const steps = visits.steps.map(([run, left]) => count(run, "step", left));
  const tool = visits.tool.map(([run]) =>
    !count(run, "recorded") ? "HALF DONE" : count(run, "next tool") ? "done, went on" : "done, stopped");
  const words = visits.llm.map(([run]) => count(run, "word"));
  const cut = visits.llm.every(([run]) => count(run, "llm saw hang-up")) ? "cut off" : "ran to the end";
  console.log(names[name].padEnd(34) + `${spread(steps)} of ${STEPS - 3}`.padEnd(21) + tally(tool).padEnd(17) + `${spread(words)}, ${cut}`);
}
server.close();
llm.close();
