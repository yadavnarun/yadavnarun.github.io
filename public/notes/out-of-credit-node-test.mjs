// The same test as out-of-credit-sdk-test.py for the OpenAI JavaScript SDK. Fake server, dummy key, no real calls.
// Run in a folder with the SDK:  npm install openai@6.49.0  then  node out-of-credit-node-test.mjs
import http from "node:http";
import OpenAI from "openai";

const replies = {
  "no money, old code": [429, "insufficient_quota", "insufficient_quota"],
  "no money, new code": [429, "credit_balance_exhausted", "insufficient_quota"],
  "plain 402": [402, null, "payment_required"],
  "really busy": [429, "rate_limit_exceeded", "rate_limit_error"],
};
let hits = 0, reply;
const server = http.createServer((req, res) => {
  req.resume().on("end", () => {
    hits++;
    const [status, code, type] = reply;
    res.writeHead(status, { "content-type": "application/json" });
    res.end(JSON.stringify({ error: { message: "fake", type, param: null, code } }));
  });
});
await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
const client = new OpenAI({ apiKey: "x", baseURL: `http://127.0.0.1:${server.address().port}/v1` });
for (const [name, r] of Object.entries(replies)) {
  hits = 0; reply = r;
  const t = performance.now();
  const e = await client.chat.completions.create({ model: "gpt-4.1", messages: [{ role: "user", content: "hi" }] }).catch((e) => e);
  console.log(name.padEnd(20), "requests", hits, ((performance.now() - t) / 1000).toFixed(1), "s", e.constructor.name, "code:", e.code);
}
server.close();
server.closeAllConnections();
