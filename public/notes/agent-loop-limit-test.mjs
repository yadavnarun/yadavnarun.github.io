// agent-loop-limit-test.mjs: the Node half of agent-loop-limit-test.py.
// A made-up model asks for a tool for ever. Who stops it, and after how many calls?
// Gives up by itself at 150 model calls. No API key, no internet: the fake server is on 127.0.0.1.
//
//   npm install openai @livekit/agents @livekit/rtc-node zod   (either one is enough)
//   node agent-loop-limit-test.mjs
import { readFileSync } from 'node:fs';
import http from 'node:http';
import { createRequire } from 'node:module';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const CAP = 150;
const need = createRequire(join(process.cwd(), 'x.js'));         // packages from the folder you run it in
const load = (name) => import(pathToFileURL(need.resolve(name)));
let calls, ran, capped, width;

function decide(names) {                                         // always the first tool on offer
  const total = Object.values(calls).reduce((a, b) => a + b, 0);
  if (total >= CAP) { capped = true; return null; }
  const name = names[0] ?? '(talks)';
  calls[name] = (calls[name] ?? 0) + 1;
  return names.length ? name : null;
}
const checkOrder = async () => { ran++; return 'Order 17: still processing'; };

async function test(title, n, run) {
  calls = {}; ran = 0; capped = false; width = n;
  let back;
  try { back = await run(); } catch (e) { back = `${e.constructor.name}: ${e.message}`; }
  const total = Object.values(calls).reduce((a, b) => a + b, 0);
  console.log(`${title.padEnd(40)} ${total} model calls, ${ran} tool runs, stopped by ${capped ? 'my cap' : 'the framework'}`);
  console.log(`${''.padEnd(40)} ${back}  ${JSON.stringify(calls)}`);
}

// ---- openai: client.chat.completions.runTools()
async function openaiTests() {
  const { default: OpenAI } = await load('openai');
  let id = 0;
  const server = http.createServer((req, res) => {
    let body = '';
    req.on('data', (d) => (body += d)).on('end', () => {
      const name = decide((JSON.parse(body).tools ?? []).map((t) => t.function.name));
      const message = name
        ? { role: 'assistant', content: null, tool_calls: Array.from({ length: width }, () => ({ id: `t${id++}`, type: 'function', function: { name, arguments: '{}' } })) }
        : { role: 'assistant', content: 'bye' };
      res.setHeader('content-type', 'application/json');
      res.end(JSON.stringify({ id: `c${id++}`, object: 'chat.completion', created: 0, model: 'fake', choices: [{ index: 0, message, finish_reason: name ? 'tool_calls' : 'stop' }] }));
    });
  });
  await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
  const client = new OpenAI({ apiKey: 'dummy', baseURL: `http://127.0.0.1:${server.address().port}`, maxRetries: 0 });
  const start = (name, fn) => client.chat.completions.runTools({
    model: 'fake', messages: [{ role: 'user', content: 'go' }],
    tools: [{ type: 'function', function: { name, description: 'x', parameters: { type: 'object', properties: {} }, function: fn } }] });
  const finish = async (runner) => {
    let answer;
    try { answer = JSON.stringify(await runner.finalContent()); } catch (e) { answer = `finalContent() throws ${e.constructor.name}: ${e.message}`; }
    return `${answer}, tool results in runner.messages: ${runner.messages.filter((m) => m.role === 'tool').length}`;
  };
  await test('openai runTools', 1, () => finish(start('check_order', checkOrder)));
  await test('openai runTools, three at once', 3, () => finish(start('check_order', checkOrder)));
  await test('openai runTools, only await done()', 1, async () => { await start('check_order', checkOrder).done(); return 'done() returns, no error'; });
  await test('openai runTools, sub-agent', 1, () => finish(start('ask_specialist', async () => {
    const inner = start('check_order', checkOrder);
    await inner.done();
    return String(inner.messages.at(-1).content);
  })));
  server.close();
}

// ---- @livekit/agents: AgentSession in text mode
async function livekitTests() {
  const { voice, llm, initializeLogger } = await load('@livekit/agents');
  initializeLogger({ pretty: false, level: 'error' });
  let id = 0;
  class Stream extends llm.LLMStream {
    constructor(model, p) { super(model, p); this.names = p.toolChoice === 'none' ? [] : Object.keys(p.toolCtx?.functionTools ?? p.toolCtx ?? {}); }
    async run() {
      const name = decide(this.names);
      this.queue.put({ id: `c${id++}`, delta: name
        ? { role: 'assistant', toolCalls: Array.from({ length: width }, () => llm.FunctionCall.create({ callId: `t${id++}`, name, args: '{}' })) }
        : { role: 'assistant', content: 'bye' } });
    }
  }
  class Model extends llm.LLM {
    label() { return 'fake'; }
    chat({ connOptions = { maxRetry: 0, retryIntervalMs: 0, timeoutMs: 5000 }, ...p }) { return new Stream(this, { connOptions, ...p }); }
  }
  const { z } = await load('zod');
  const tool = (name, execute) => llm.tool({ name, description: 'x', parameters: z.object({}), execute });
  class Desk extends voice.Agent {
    constructor(me, other) { super({ instructions: me, tools: [tool(`to_${other}`, async () => llm.handoff({ agent: new Desk(other, me) }))] }); }
    async onEnter() { if (this.session.history.items.length) this.session.generateReply(); }
  }
  const run = (agent) => async () => {
    const session = new voice.AgentSession({ llm: new Model() });
    await session.start({ agent });
    await session.run({ userInput: 'go' }).wait();
    for (let before = -1, now = 0; before !== now;) {             // replies started by onEnter can outlive run()
      before = now; await new Promise((ok) => setTimeout(ok, 100));
      now = Object.values(calls).reduce((a, b) => a + b, 0);
    }
    const items = session.history.items;
    const said = items.filter((i) => i.type === 'message' && i.role === 'assistant').at(-1)?.textContent;
    const kept = items.filter((i) => i.type === 'function_call_output').length;
    await session.close();
    return `answer ${JSON.stringify(said)}, tool results in session.history: ${kept}`;
  };
  await test('LiveKit Agents', 1, run(new voice.Agent({ instructions: 'x', tools: [tool('check_order', checkOrder)] })));
  await test('LiveKit Agents, three at once', 3, run(new voice.Agent({ instructions: 'x', tools: [tool('check_order', checkOrder)] })));
  await test('LiveKit Agents, handover', 1, run(new Desk('sales', 'billing')));
}

for (const [name, run] of [['openai', openaiTests], ['@livekit/agents', livekitTests]]) {
  let version;
  try { version = JSON.parse(readFileSync(join(process.cwd(), 'node_modules', name, 'package.json'))).version; } catch { console.log(`skipped ${name}: not installed here`); continue; }
  console.log(`\n===== ${name} ${version}`);
  await run();
}
process.exit(0);
