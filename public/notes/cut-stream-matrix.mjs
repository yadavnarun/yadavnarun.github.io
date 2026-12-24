// The Node half: the official `openai` package against cut-stream-server.py.
//   npm install openai
//   python cut-stream-server.py &
//   node cut-stream-matrix.mjs
import OpenAI from 'openai';

const HOST = process.env.CUT_SERVER ?? 'http://127.0.0.1:8399';
const client = new OpenAI({ apiKey: 'not-a-key', baseURL: HOST + '/v1', maxRetries: 0 });
const messages = [{ role: 'user', content: 'refund order A1' }];
const parameters = {
  type: 'object', required: ['order_id', 'amount'],
  properties: { order_id: { type: 'string' }, amount: { type: 'integer' } },
};
const tools = [{ type: 'function', function: { name: 'refund', parameters } }];
let ran = [];
const runnable = [{ type: 'function', function: {
  name: 'refund', parameters, parse: JSON.parse, function: (a) => { ran.push(a.amount); return 'refunded'; } } }];

const cases = {
  'chat, stream: true': async (model) => {
    let args = '', finish = null;
    for await (const c of await client.chat.completions.create({ model, messages, tools, stream: true })) {
      finish = c.choices[0].finish_reason ?? finish;
      args += c.choices[0].delta.tool_calls?.[0]?.function?.arguments ?? '';
    }
    return `args '${args}', finish_reason ${finish}`;
  },
  'chat, finalChatCompletion()': async (model) => {
    const { choices: [c] } = await client.chat.completions.stream({ model, messages, tools }).finalChatCompletion();
    return `args '${c.message.tool_calls[0].function.arguments}', finish_reason ${c.finish_reason}`;
  },
  'chat, runTools({ stream: true })': async (model) =>
    `answer '${await client.chat.completions.runTools({ model, messages, tools: runnable, stream: true }).finalContent()}'`,
  'Responses, stream: true': async (model) => {
    let args = '', last;
    for await (const e of await client.responses.create({ model, input: 'hi', stream: true })) {
      last = e.type;
      if (last === 'response.function_call_arguments.delta') args += e.delta;
    }
    return `args '${args}', last event ${last}`;
  },
  'Responses, finalResponse()': async (model) => {
    const r = await client.responses.stream({ model, input: 'hi' }).finalResponse();
    return `args '${r.output[0].arguments}', status ${r.status}`;
  },
};

for (const ending of process.argv.length > 2 ? process.argv.slice(2) : ['full', 'clean', 'close', 'drop', 'lie']) {
  console.log(`\n== ${ending} ==`);
  for (const [name, run] of Object.entries(cases)) {
    ran = [];
    const out = await run(ending).catch((e) => `RAISED ${e.constructor.name}: ${e.message}`);
    console.log(name.padEnd(34), out, ran.length ? ` | TOOL RAN WITH [${ran}]` : '');
  }
}
