#!/usr/bin/env node
// stringified-args.mjs: the model sends a list, an object or a number as text. What do the Node libraries do?
//
// A fake model server on 127.0.0.1 makes the tool call for the OpenAI rows. All data is made up. No API key,
// no internet. Node 22 or newer.
//
//     node stringified-args.mjs [folder with node_modules]
//
// It tests what it finds in that folder (default: the current one) and skips the rest: @livekit/agents, openai, zod 4.
import http from 'node:http'
import path from 'node:path'
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'

const dir = path.resolve(process.argv[2] ?? '.')
const require = createRequire(path.join(dir, 'x.js'))
const load = async name => { try { return await import(pathToFileURL(require.resolve(name)).href) } catch { return null } }
const version = name => { try { return require(path.join(dir, 'node_modules', name, 'package.json')).version } catch { return '?' } }
const zod = await load('zod')
if (!zod) { console.error('needs zod 4 in that folder'); process.exit(1) }
const { z } = zod
const LIST = '["red", "blue"]', OBJ = '{"a": 1}', ADDRESS = '{"city": "Springfield", "zip": "01101"}'
const address = z.object({ city: z.string(), zip: z.string() })
const CASES = {          // name: [schema of the parameter, what the model sends, what the tool should get]
  'list': [z.array(z.string()), LIST, ['red', 'blue']],
  'dict': [z.record(z.string(), z.number()), OBJ, { a: 1 }],
  'model': [address, ADDRESS, JSON.parse(ADDRESS)],
  'list inside a model': [z.object({ tags: z.array(z.string()) }), { tags: LIST }, { tags: ['red', 'blue'] }],
  'models inside a list': [z.array(address), [ADDRESS], [JSON.parse(ADDRESS)]],
  'int': [z.number().int(), '3', 3],
  'bool': [z.boolean(), 'false', false],
  'null for int or None': [z.number().int().nullable(), 'null', null],
  'null for list or None': [z.array(z.string()).nullable(), 'null', null],
  'list or None': [z.array(z.string()).nullable(), LIST, ['red', 'blue']],
  'list, encoded twice': [z.array(z.string()), JSON.stringify(LIST), ['red', 'blue']],
  'list, Python quotes': [z.array(z.string()), "['red', 'blue']", ['red', 'blue']],
  'plain text for a list': [z.array(z.string()), 'red', 'an error'],
  'str': [z.string(), LIST, LIST],
  'str or None': [z.string().nullable(), LIST, LIST],
  'str or list': [z.union([z.string(), z.array(z.string())]), LIST, LIST],
  'str or dict': [z.union([z.string(), z.record(z.string(), z.any())]), OBJ, OBJ],
  'str or int': [z.union([z.string(), z.number()]), '0042', '0042'],
  'Any': [z.any(), OBJ, OBJ],
}
let args, got, bodies = []
const server = http.createServer((req, res) => {
  let raw = ''
  req.on('data', d => raw += d).on('end', () => {
    bodies.push(JSON.parse(raw))
    const call = bodies.length === 1
    const message = call ? { role: 'assistant', content: null, tool_calls: [{ id: 't1', type: 'function', function: { name: 'save', arguments: JSON.stringify(args) } }] } : { role: 'assistant', content: 'bye' }
    res.setHeader('content-type', 'application/json')
    res.end(JSON.stringify({ id: 'c1', object: 'chat.completion', created: 0, model: 'fake', choices: [{ index: 0, message, finish_reason: call ? 'tool_calls' : 'stop' }] }))
  })
}).listen(0, '127.0.0.1')
await new Promise(r => server.once('listening', r))

const report = async (title, run) => {
  console.log(`\n===== ${title}`)
  let example
  for (const [name, [schema, sent, wanted]] of Object.entries(CASES)) {
    args = { name: 'x', value: sent }; got = undefined; bodies = []
    let text, died
    try { text = await run(z.object({ name: z.string(), value: schema })) } catch (e) { died = `${e.constructor.name}: ${e.message}` }
    const same = JSON.stringify(got) === JSON.stringify(wanted)
    const result = got !== undefined ? (same ? 'ok' : wanted === sent ? 'TURNED INTO' : 'WRONG VALUE') : died ? 'RUN DIES' : 'error'
    if (name === 'list') example = died ?? text
    console.log(`  ${name.padEnd(24)}${result.padEnd(13)}${got === undefined ? (died ?? text).replace(/\s+/g, ' ').slice(0, 230) : JSON.stringify(got)}`)
  }
  if (got === undefined || example) console.log("  -- the full text in the case 'list':\n     " + (example ?? '').replace(/\n/g, '\n     '))
}

const openai = await load('openai'), helper = await load('openai/helpers/zod')
if (openai) {
  const client = new openai.default({ apiKey: 'dummy', baseURL: `http://127.0.0.1:${server.address().port}`, maxRetries: 0 })
  const run = async tool => {
    await client.chat.completions.runTools({ model: 'fake', messages: [{ role: 'user', content: 'go' }], tools: [tool] }).finalContent()
    return bodies[1].messages.at(-1).content
  }
  const fn = a => { got = a.value; return 'saved' }
  await report(`openai ${version('openai')}, runTools with parse: JSON.parse`, schema => run({ type: 'function', function: {
    name: 'save', description: 'Save one value.', parse: JSON.parse, parameters: z.toJSONSchema(schema), function: fn } }))
  if (helper) await report(`openai ${version('openai')}, runTools with zodFunction`, schema => run(helper.zodFunction({ name: 'save', parameters: schema, function: fn })))
}
const lk = await load('@livekit/agents')
if (lk) {
  lk.initializeLogger({ pretty: false, level: 'silent' })
  await report(`@livekit/agents ${version('@livekit/agents')}`, async schema => {
    const save = lk.llm.tool({ name: 'save', description: 'Save one value.', parameters: schema, execute: async a => { got = a.value; return 'saved' } })
    const call = lk.llm.FunctionCall.create({ callId: 't1', name: 'save', args: JSON.stringify(args) })
    return (await lk.llm.executeToolCall(call, new lk.llm.ToolContext([save]))).output
  })
}

console.log(`\n===== zod ${version('zod')} on its own: coerce turns text into a value, and not always the right one`)
const attempt = (label, schema, input) => { const r = schema.safeParse(input); console.log(`  ${label.padEnd(38)}${JSON.stringify(input).padEnd(12)} ${r.success ? JSON.stringify(r.data) : 'error: ' + r.error.issues[0].message}`) }
attempt('z.array(z.string())', z.array(z.string()), LIST)
for (const t of ['false', '0', 'null']) attempt('z.coerce.boolean()', z.coerce.boolean(), t)
for (const t of ['', 'null', '0042']) attempt('z.coerce.number()', z.coerce.number(), t)
for (const t of ['false', 'null']) attempt('z.stringbool()', z.stringbool(), t)

// The fix for a zod server, one parameter at a time. The published schema must keep its type.
const fromText = schema => z.preprocess(v => {
  if (typeof v !== 'string' || !/^\s*[[{]/.test(v)) return v
  try { return JSON.parse(v) } catch { return v }
}, schema)
console.log('\n===== fromText(), the wrapper from the article')
for (const t of [LIST, '["red"', 'red', "['red']", ['red']]) attempt('fromText(z.array(z.string()))', fromText(z.array(z.string())), t)
attempt('fromText(z.record(...))', fromText(z.record(z.string(), z.number())), OBJ)
console.log('  published schema:', JSON.stringify(z.toJSONSchema(z.object({ tags: fromText(z.array(z.string())) }), { io: 'input' })))
server.close()
process.exit(0)
