#!/usr/bin/env node
// duplicate-tool-table.mjs: two tools with the same name in the Node libraries. Which one runs?
//
//     node duplicate-tool-table.mjs [folder with node_modules]
//
// Tests openai (runTools) and @livekit/agents if they're in that folder, and skips the rest. A dummy model server on
// 127.0.0.1 always answers with one call to update_order. All made up. No API key, no internet. Node 22 or newer.
import http from 'node:http'
import path from 'node:path'
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'

const dir = path.resolve(process.argv[2] ?? '.')
const require = createRequire(path.join(dir, 'x.js'))
const load = async name => { try { return await import(pathToFileURL(require.resolve(name)).href) } catch { return null } }
const version = name => require(path.join(dir, 'node_modules', name, 'package.json')).version
const TEXT = { preview: 'Show what would change in an order. Saves nothing.', save: 'Save the changes to an order.' }
const parameters = { type: 'object', properties: { order_id: { type: 'string' } }, required: ['order_id'] }
let bodies = [], ran = []

const server = http.createServer((req, res) => {
  let raw = ''
  req.on('data', d => raw += d).on('end', () => {
    bodies.push(JSON.parse(raw))
    const first = bodies.length === 1
    const call = { id: 'c1', type: 'function', function: { name: 'update_order', arguments: '{"order_id":"AC-1042"}' } }
    const message = first ? { role: 'assistant', content: null, tool_calls: [call] } : { role: 'assistant', content: 'done' }
    res.setHeader('content-type', 'application/json')
    res.end(JSON.stringify({ id: 'c', object: 'chat.completion', created: 1, model: 'dummy', choices: [{ index: 0, message, finish_reason: first ? 'tool_calls' : 'stop' }] }))
  })
}).listen(0, '127.0.0.1')
await new Promise(r => server.once('listening', r))

const runs = []
const openai = await load('openai')
if (openai) runs.push([`OpenAI Node ${version('openai')}, runTools`, async order => {
  const client = new openai.OpenAI({ apiKey: 'dummy', baseURL: `http://127.0.0.1:${server.address().port}/v1`, maxRetries: 0 })
  await client.chat.completions.runTools({ model: 'dummy', messages: [{ role: 'user', content: 'go' }], tools: order.map(w => ({
    type: 'function', function: { name: 'update_order', description: TEXT[w], parameters, parse: JSON.parse, function: () => { ran.push(w); return `${w} ran` } } })) }).done()
}])
const livekit = await load('@livekit/agents')
if (livekit) runs.push([`LiveKit Agents Node ${version('@livekit/agents')}`, async order => {
  livekit.initializeLogger?.({ pretty: false, level: 'silent' })
  new livekit.voice.Agent({ instructions: 'x', tools: order.map(w => livekit.llm.tool({ name: 'update_order', description: TEXT[w], parameters, execute: () => ran.push(w) })) })
}])
runs.push(['Plain JavaScript, {...first, ...second}', async order => {   // how a tools object gets merged
  const [a, b] = order.map(w => ({ update_order: { description: TEXT[w], run: () => ran.push(w) } }))
  const tools = { ...a, ...b }
  bodies.push({ tools: Object.values(tools) })
  tools.update_order.run()
}])

for (const [label, run] of runs) {
  console.log(`\n${label}`)
  for (const order of [['preview', 'save'], ['save', 'preview']]) {
    bodies = []; ran = []
    let error = ''
    try { await run(order) } catch (e) { error = `${e.name}: ${e.message}` }
    const sent = (bodies[0]?.tools ?? []).map(t => Object.keys(TEXT).find(w => TEXT[w] === (t.function ?? t).description))
    console.log(`  ${order.join(' then ').padEnd(18)} model sees: ${(sent.join(' + ') || 'nothing sent').padEnd(16)} ran: ${ran.join(' + ') || 'nothing'}  ${error || 'silent'}`)
  }
}
server.close()
process.exit(0)
