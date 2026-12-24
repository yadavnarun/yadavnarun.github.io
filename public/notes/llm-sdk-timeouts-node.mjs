// The Node half of llm-sdk-timeouts.py: what does `timeout` cover in the OpenAI JavaScript SDK?
// Starts fake servers on 127.0.0.1 and uses a dummy key. No real API calls. Takes about 15 seconds.
// Run in an empty folder: npm install openai@6.49.0 && node llm-sdk-timeouts-node.mjs
// 6.49.0 is what I ran. Since 7.5.0 the SDK also times out the body of non-stream calls (I read that, didn't run it).
import http from "node:http";
import OpenAI from "openai";

const LIMIT = 2000, SILENCE = 8000;
const CHAT = JSON.stringify({ id: "x", object: "chat.completion", created: 1, model: "gpt-4.1",
  choices: [{ index: 0, finish_reason: "stop", message: { role: "assistant", content: "ok" } }] });

async function run(label, mode, options = {}, body = {}) {
  const seen = [];
  const server = http.createServer((req, res) => {
    req.resume();
    seen.push(req.headers);
    if (mode === "hang") return;                       // accept the request, never answer
    if (mode === "500") return res.writeHead(500, { "content-type": "application/json" }).end('{"error":{"message":"fake"}}');
    res.writeHead(200, { "content-type": body.stream ? "text/event-stream" : "application/json" });
    res.write(body.stream ? ": keep-alive\n\n" : " "); // headers and one byte, then silence, then the answer
    setTimeout(() => res.end(body.stream ? "data: [DONE]\n\n" : CHAT), SILENCE);
  });
  await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  const client = new OpenAI({ apiKey: "x", baseURL: `http://127.0.0.1:${server.address().port}/v1`, ...options });
  const start = performance.now();
  let end = "finished, no error";
  try {
    const r = await client.chat.completions.create({ model: "gpt-4.1", messages: [{ role: "user", content: "hi" }], ...body });
    if (body.stream) for await (const _ of r);
  } catch (e) { end = e.constructor.name; }
  const took = ((performance.now() - start) / 1000).toFixed(1);
  const keys = seen.filter((h) => "idempotency-key" in h).length;
  console.log(`${label.padEnd(42)}${seen.length} request(s), ${took}s  ${end}, idempotency headers: ${keys}`);
  server.closeAllConnections();
  server.close();
}

console.log(`openai ${(await import("openai/version")).VERSION}, node ${process.version}, default timeout ${new OpenAI({ apiKey: "x" }).timeout / 1000}s`);
await run("500", "500");
await run("hang, timeout 2s", "hang", { timeout: LIMIT });
await run("no stream: 8s of silence after headers", "silent", { timeout: LIMIT });
await run("stream: 8s of silence after headers", "silent", { timeout: LIMIT }, { stream: true });
