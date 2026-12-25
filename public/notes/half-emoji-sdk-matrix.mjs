#!/usr/bin/env node
// What does the OpenAI Node SDK (and plain fetch) do with half an emoji? No real API is called.
//
// Starts a fake provider on 127.0.0.1, puts one lone surrogate into one place of a small
// tool-calling chat, sends it, and prints the raw bytes that arrived.
//
//   npm install openai && node half-emoji-sdk-matrix.mjs
//
// Add @anthropic-ai/sdk to the install and it's tested too.
// From https://narun.in/notes/no-low-surrogate-in-string-surrogates-not-allowed-llm-api (MIT licence)
import http from "node:http";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const require = createRequire(join(process.cwd(), "x.js"));       // packages of the folder you run it in
const load = async (name) => {
  try {
    const main = require.resolve(name);
    const root = main.slice(0, main.lastIndexOf(join("node_modules", name)) + join("node_modules", name).length);
    return [await import(pathToFileURL(main)), JSON.parse(readFileSync(join(root, "package.json"))).version];
  } catch (e) { return [null, e.code]; }
};

const ok = {
  "/messages": { id: "m", type: "message", role: "assistant", model: "m", stop_reason: "end_turn", content: [{ type: "text", text: "ok" }], usage: { input_tokens: 1, output_tokens: 1 } },
  "/chat/completions": { id: "c", object: "chat.completion", created: 1, model: "m", choices: [{ index: 0, finish_reason: "stop", message: { role: "assistant", content: "ok" } }] },
  "/responses": { id: "r", object: "response", created_at: 1, model: "m", status: "completed", output: [] },
};
let bodies = [];
const server = http.createServer((req, res) => {
  const parts = [];
  req.on("data", (d) => parts.push(d)).on("end", () => {
    bodies.push(Buffer.concat(parts));
    const hit = Object.keys(ok).find((k) => req.url.split("?")[0].endsWith(k));
    res.setHeader("content-type", "application/json").end(JSON.stringify(ok[hit] ?? {}));
  });
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const url = `http://127.0.0.1:${server.address().port}`;

const places = ["user", "system", "tool result", "tool args"];
const halves = { high: "\ud83d", low: "\ude00", whole: "\u{1f600}" };
const chat = (t) => [
  { role: "system", content: t.system }, { role: "user", content: t.user },
  { role: "assistant", content: null, tool_calls: [{ id: "c1", type: "function", function: { name: "look", arguments: `{"q":"${t["tool args"]}"}` } }] },
  { role: "tool", tool_call_id: "c1", content: t["tool result"] }];
const items = (t) => [{ role: "user", content: t.user },
  { type: "function_call", call_id: "c1", name: "look", arguments: `{"q":"${t["tool args"]}"}` },
  { type: "function_call_output", call_id: "c1", output: t["tool result"] }];
const claude = (t) => [{ role: "user", content: t.user },
  { role: "assistant", content: [{ type: "tool_use", id: "c1", name: "look", input: { q: t["tool args"] } }] },
  { role: "user", content: [{ type: "tool_result", tool_use_id: "c1", content: t["tool result"] }] }];

const clients = [];
const [oa, oaV] = await load("openai");
if (oa) {
  const c = new oa.OpenAI({ apiKey: "x", baseURL: url + "/v1", maxRetries: 0 });
  clients.push([`openai ${oaV}, chat.completions`, (t) => c.chat.completions.create({ model: "m", messages: chat(t) })]);
  clients.push([`openai ${oaV}, responses`, (t) => c.responses.create({ model: "m", instructions: t.system, input: items(t) })]);
} else console.log("openai: skipped,", oaV);
const [an, anV] = await load("@anthropic-ai/sdk");
if (an) {
  const c = new an.Anthropic({ apiKey: "x", baseURL: url, maxRetries: 0 });
  clients.push([`@anthropic-ai/sdk ${anV}, messages`, (t) => c.messages.create({ model: "m", max_tokens: 9, system: t.system, messages: claude(t) })]);
} else console.log("@anthropic-ai/sdk: skipped,", anV);
const post = (body) => fetch(url + "/v1/chat/completions", { method: "POST", body });
clients.push([`Node ${process.version} fetch, body: JSON.stringify(...)`, (t) => post(JSON.stringify({ messages: chat(t) }))]);
clients.push([`Node ${process.version} fetch, body put together as a plain string`, (t) => post(Object.values(t).join("|"))]);

const verdict = (raw) => {
  const s = raw.toString("latin1").toLowerCase();
  if (s.includes("\\ud83d\\ude00") || s.includes("\xf0\x9f\x98\x80")) return "sends the whole emoji";
  if (s.includes("\\\\ud83d") || s.includes("\\\\ude00")) return "sends it escaped twice";
  if (s.includes("\\ud83d") || s.includes("\\ude00")) return "sends the escaped half";
  if (s.includes("\xef\xbf\xbd") || s.includes("\\ufffd")) return "sends a replacement character";
  return "sends something else";
};
for (const [name, send] of clients) {
  console.log(`\n${name}`);
  for (const half of Object.keys(halves)) for (const place of places) {
    bodies = [];
    let error = "";
    const t = Object.fromEntries(places.map((p) => [p, p === place ? `AA${halves[half]}ZZ` : "plain"]));
    try { await send(t); } catch (e) { error = `${e.name}: ${e.message}`; }
    const b = bodies[0], cut = b && b.subarray(b.indexOf("AA"), b.indexOf("ZZ") + 2);
    const show = cut ? cut.toString("latin1").replace(/[^ -~]/g, (c) => "\\x" + c.charCodeAt(0).toString(16)) : "";
    console.log(`  ${half.padEnd(5)} ${place.padEnd(11)} requests=${bodies.length}  ${b ? verdict(cut) : "nothing sent"}  ${show} ${error}`);
  }
}
server.close();
