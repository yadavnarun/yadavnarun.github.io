// Which optional tool arguments does your Node framework turn into required ones?
// Same idea as strict-required-fields.py: a fake LLM on 127.0.0.1 reads the real request and
// answers with the SHORTEST call the schema allows for "change the email". No API key.
//
//   npm i openai zod @livekit/agents      (leave out what you don't use, it gets skipped)
//   node strict-required-fields.mjs           the table
//   node strict-required-fields.mjs --schema  the raw schemas too
//
// Node 20+, zod 4. MIT licence.
import { createServer } from 'node:http'
import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { dirname, join } from 'node:path'

const NAME = 'update_customer'
const SAID = { customer_id: 'c_1', email: 'new@example.com' }
const require = createRequire(join(process.cwd(), 'x.js'))   // looks in the folder you run it from
const load = async name => { try { return await import(require.resolve(name)) } catch { return null } }
const version = name => {
  let dir = dirname(require.resolve(name))
  for (;; dir = dirname(dir)) {
    try { const p = JSON.parse(readFileSync(join(dir, 'package.json'))); if (p.name === name) return p.version } catch {}
    if (dir === dirname(dir)) return '?'
  }
}

const nullable = p => p.type === 'null' || (Array.isArray(p.type) && p.type.includes('null')) || (p.anyOf ?? []).some(nullable)
const shortestCall = s => Object.fromEntries(Object.entries(s.properties).flatMap(([k, p]) =>
  k in SAID ? [[k, SAID[k]]]
    : !(s.required ?? []).includes(k) ? []
      : [[k, nullable(p) ? null : p.default ?? 'en']]))

let wire = {}
const http = createServer(async (req, res) => {
  let text = ''
  for await (const part of req) text += part
  const body = JSON.parse(text)
  const f = body.tools[0].function
  wire = { schema: f.parameters, strict: f.strict ?? 'not sent', args: shortestCall(f.parameters) }
  const call = { index: 0, id: 'call_1', type: 'function', function: { name: NAME, arguments: JSON.stringify(wire.args) } }
  const msg = { role: 'assistant', content: null, tool_calls: [call] }
  const out = { id: 'x', created: 1, model: 'm', usage: { prompt_tokens: 1, completion_tokens: 1, total_tokens: 2 } }
  const choice = { index: 0, finish_reason: 'tool_calls' }
  res.writeHead(200, { 'content-type': body.stream ? 'text/event-stream' : 'application/json' })
  res.end(body.stream
    ? `data: ${JSON.stringify({ ...out, object: 'chat.completion.chunk', choices: [{ ...choice, delta: msg }] })}\n\ndata: [DONE]\n\n`
    : JSON.stringify({ ...out, object: 'chat.completion', choices: [{ ...choice, message: msg }] }))
}).listen(0, '127.0.0.1')
await new Promise(r => http.once('listening', r))
const url = `http://127.0.0.1:${http.address().port}/v1`

const zod = await load('zod')
const openai = await load('openai')
const zodHelper = await load('openai/helpers/zod')
const livekit = await load('@livekit/agents')
const z = zod?.z
const shape = phone => z.object({ customer_id: z.string(), email: phone(), phone: phone(), language: z.string().default('en') })
const optional = () => z.string().optional()
const nullish = () => z.string().nullish()

let got
const viaOpenAI = field => async () => {
  const client = new openai.default({ baseURL: url, apiKey: 'x' })
  const tool = zodHelper.zodFunction({ name: NAME, parameters: shape(field) })
  const r = await client.chat.completions.parse({ model: 'gpt-4.1', messages: [{ role: 'user', content: 'hi' }], tools: [tool] })
  got = r.choices[0].message.tool_calls[0].function.parsed_arguments
}
const viaLiveKit = (field, strictToolSchema) => async () => {
  livekit.initializeLogger({ pretty: false, level: 'silent' })
  const { llm, inference } = livekit
  const tool = llm.tool({ name: NAME, description: 'Update a customer.', parameters: shape(field), execute: async a => { got = a; return 'saved' } })
  const toolCtx = llm.toToolContext([tool])
  const chatCtx = llm.ChatContext.empty()
  chatCtx.addMessage({ role: 'user', content: 'hi' })
  const model = new inference.LLM({ model: 'openai/gpt-4.1', baseURL: url, apiKey: 'x', apiSecret: 'x', strictToolSchema })
  for await (const chunk of model.chat({ chatCtx, toolCtx }))
    for (const c of chunk.delta?.toolCalls ?? []) await llm.executeToolCall(c, toolCtx)
}

if (!z || !(livekit || zodHelper)) {
  console.log('Nothing to test here. Run it in a folder that has zod plus openai or @livekit/agents.')
  process.exit(1)
}
const setups = [
  [livekit, 'LiveKit Agents, .optional()', viaLiveKit(optional)],
  [livekit, 'LiveKit Agents, .optional(), strictToolSchema', viaLiveKit(optional, true)],
  [livekit, 'LiveKit Agents, .nullish()', viaLiveKit(nullish)],
  [livekit, 'LiveKit Agents, .nullish(), strictToolSchema', viaLiveKit(nullish, true)],
  [zodHelper, 'OpenAI zodFunction, .optional()', viaOpenAI(optional)],
  [zodHelper, 'OpenAI zodFunction, .nullish()', viaOpenAI(nullish)],
]
console.log(`${'setup'.padEnd(47)}${'strict'.padEnd(10)}${'required besides id'.padEnd(24)}${'phone in call'.padEnd(15)}function got`)
for (const [present, label, run] of setups) {
  if (!present) continue
  wire = {}; got = undefined
  let error = ''
  try { await run() } catch (e) { error = `${e.constructor.name}: ${e.message}`.slice(0, 200) }
  if (!wire.args) { console.log(label.padEnd(47) + 'no request sent. ' + error); continue }
  const required = (wire.schema.required ?? []).filter(k => k !== 'customer_id').join(', ') || '-'
  const phone = 'phone' in wire.args ? JSON.stringify(wire.args.phone) : 'left out'
  console.log(label.padEnd(47) + String(wire.strict).padEnd(10) + required.padEnd(24) + phone.padEnd(15) + JSON.stringify(got) + error)
  if (process.argv.includes('--schema')) console.log('   ', JSON.stringify(wire.schema.properties))
}
console.log('\n' + [['@livekit/agents', livekit], ['openai', openai], ['zod', zod]].filter(x => x[1]).map(([n]) => `${n} ${version(n)}`).join(', '))
http.close(); http.closeAllConnections()
process.exit(0)
