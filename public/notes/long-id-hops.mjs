#!/usr/bin/env node
// long-id-hops.mjs: send long IDs through Node's JSON and the Node packages agents use. Which step changes the digits?
//
// A fake model server on 127.0.0.1 writes the tool call for the SDK rows, and the script reads the raw text of
// the SDK's next request. The long ID is the example in Claude Code issue 78762. Tool and model are made up.
// No API key, no internet. Node 22 or newer.
//
//     node long-id-hops.mjs [folder with node_modules]
//
// It tests what it finds in that folder (default: the current one) and skips the rest: @bufbuild/protobuf 1.x,
// @livekit/agents, destr, jsonrepair, openai, partial-json, secure-json-parse, zod 4.
import http from 'node:http'
import path from 'node:path'
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'

const dir = path.resolve(process.argv[2] ?? '.')
const require = createRequire(path.join(dir, 'x.js'))
const LONG = '1915883588174806058', EDGE = '9007199254740993', ZEROS = '00071234'
const load = async name => { try { return await import(pathToFileURL(require.resolve(name)).href) } catch (e) { return null } }
const version = name => { try { return require(path.join(dir, 'node_modules', name, 'package.json')).version } catch { return '?' } }
const text = v => typeof v === 'bigint' ? v.toString() : typeof v === 'string' ? v : JSON.stringify(v, (_, x) => typeof x === 'bigint' ? JSON.rawJSON(x.toString()) : x)
const judge = (out, id) => new RegExp(`(?<!\\d)${id}(?![\\d.eE])`).test(text(out)) ? 'exact' : `CHANGED to ${text(out)}`
const show = async (name, fn, ids = [LONG, EDGE, ZEROS]) => {
  console.log(`  ${name}`)
  for (const id of ids) {
    let r
    try { r = judge(await fn(id), id) } catch (e) { r = `ERROR ${e.name}: ${String(e.message).replace(/\s+/g, ' ').slice(0, 150)}` }
    console.log(`      ${id.padEnd(20)} ${r}`)
  }
}

console.log(`===== parsers, given an unquoted number (Node ${process.version})`)
await show('JSON.parse', id => JSON.parse(`{"id": ${id}}`))
const exact = (_, v, ctx) => typeof v === 'number' && Number.isInteger(v) && !Number.isSafeInteger(v) && /^-?\d+$/.test(ctx?.source ?? '') ? ctx.source : v
await show('fetch Response.json()', id => new Response(`{"id": ${id}}`).json())
await show('JSON.parse with the reviver from the article', id => JSON.parse(`{"id": ${id}}`, exact))
const mcp = id => `{"jsonrpc":"2.0","id":1,"result":{"content":[{"type":"text","text":"{\\"next_id\\": ${id}}"}],"structuredContent":{"next_id":${id}}}}`
await show('MCP-shaped message through JSON.parse, text content', id => JSON.parse(mcp(id)).result.content[0].text)
await show('MCP-shaped message through JSON.parse, structuredContent', id => JSON.parse(mcp(id)).result.structuredContent)

let m
if (m = await load('jsonrepair')) {
  await show(`jsonrepair ${version('jsonrepair')}, the repaired text`, id => m.jsonrepair(`{'id': ${id},`))
  await show('jsonrepair, then JSON.parse', id => JSON.parse(m.jsonrepair(`{'id': ${id},`)))
}
if (m = await load('partial-json')) await show(`partial-json ${version('partial-json')}`, id => m.parse(`{"id": ${id}, "x`))
if (m = await load('secure-json-parse')) await show(`secure-json-parse ${version('secure-json-parse')}`, id => (m.default ?? m).parse(`{"id": ${id}}`))
if (m = await load('destr')) await show(`destr ${version('destr')}`, id => (m.destr ?? m.default)(`{"id": ${id}}`))
if (m = await load('@bufbuild/protobuf')) {
  await show(`@bufbuild/protobuf ${version('@bufbuild/protobuf')}, Struct there and back`, id => m.Struct.fromJsonString(`{"id": ${id}}`).toJsonString())
  await show('@bufbuild/protobuf, Int64Value given a quoted number', id => m.Int64Value.fromJsonString(`"${id}"`).toJsonString(), [LONG, EDGE])
}
const zod = await load('zod')
if (zod) {
  const { z } = zod
  console.log(`\n===== zod ${version('zod')}, after JSON.parse of an unquoted number`)
  await show('z.number()', id => z.object({ id: z.number() }).parse(JSON.parse(`{"id": ${id}}`)), [LONG, EDGE])
  await show('z.number().int()', id => z.object({ id: z.number().int() }).parse(JSON.parse(`{"id": ${id}}`)), [LONG, EDGE])
  await show('z.string()', id => z.object({ id: z.string() }).parse(JSON.parse(`{"id": ${id}}`)), [LONG, EDGE])
  await show('z.string(), ID in quotes', id => z.object({ id: z.string() }).parse(JSON.parse(`{"id": "${id}"}`)))
  console.log('  JSON schema for z.number().int():', JSON.stringify(z.toJSONSchema(z.number().int())))
}

// ---- SDKs with a fake model
let args = '', bodies = []
const server = http.createServer((req, res) => {
  let raw = ''
  req.on('data', d => raw += d).on('end', () => {
    bodies.push(raw)
    const call = bodies.length === 1
    const message = call ? { role: 'assistant', content: null, tool_calls: [{ id: 't1', type: 'function', function: { name: 'get_order', arguments: args } }] } : { role: 'assistant', content: 'bye' }
    res.setHeader('content-type', 'application/json')
    res.end(JSON.stringify({ id: 'c1', object: 'chat.completion', created: 0, model: 'fake', choices: [{ index: 0, message, finish_reason: call ? 'tool_calls' : 'stop' }] }))
  })
}).listen(0, '127.0.0.1')
await new Promise(r => server.once('listening', r))
const baseURL = `http://127.0.0.1:${server.address().port}`
const CASES = [['long number', LONG, LONG], ['2^53+1 as number', EDGE, EDGE], ['zeros in quotes', `"${ZEROS}"`, ZEROS], ['long in quotes', `"${LONG}"`, LONG]]

const openai = await load('openai')
if (openai) {
  for (const type of ['integer', 'string']) for (const [name, written, id] of CASES) {
    if (name === CASES[0][0]) console.log(`\n===== openai ${version('openai')}, runTools with parse: JSON.parse, tool with type ${type}`)
    let got
    args = `{"order_id": ${written}}`; bodies = []
    const client = new openai.default({ apiKey: 'dummy', baseURL, maxRetries: 0 })
    await client.chat.completions.runTools({ model: 'fake', messages: [{ role: 'user', content: 'go' }], tools: [{ type: 'function', function: {
      name: 'get_order', description: 'Look up one order.', parse: JSON.parse, parameters: { type: 'object', properties: { order_id: { type } } },
      function: a => { got = a.order_id; return { next_id: got } } } }] }).finalContent()
    const result = JSON.parse(bodies[1]).messages.at(-1).content       // a string, so its digits are untouched
    console.log(`  ${name.padEnd(18)} to tool: ${judge(got, id)}   tool hands it back, to model: ${judge(result, id)}`)
  }
}
const lk = await load('@livekit/agents')
if (lk && zod) {
  lk.initializeLogger({ pretty: false, level: 'silent' })
  for (const [label, type] of [['z.number()', zod.z.number()], ['z.number().int()', zod.z.number().int()], ['z.string()', zod.z.string()]]) {
    console.log(`\n===== @livekit/agents ${version('@livekit/agents')}, tool with ${label}`)
    for (const [name, written, id] of CASES) {
      let got
      const get_order = lk.llm.tool({ name: 'get_order', description: 'Look up one order.', parameters: zod.z.object({ order_id: type }), execute: async a => { got = a.order_id; return { next_id: got } } })
      const call = lk.llm.FunctionCall.create({ callId: 't1', name: 'get_order', args: `{"order_id": ${written}}` })
      const out = await lk.llm.executeToolCall(call, new lk.llm.ToolContext([get_order])).catch(e => ({ output: `${e.name}: ${e.message}` }))
      console.log(`  ${name.padEnd(18)} to tool: ${got === undefined ? 'ERROR, tool didn\'t run. Model gets: ' + out.output.replace(/\s+/g, ' ').slice(0, 170) : judge(got, id) + '   to model: ' + judge(out.output, id)}`)
    }
  }
}
server.close()
process.exit(0)
