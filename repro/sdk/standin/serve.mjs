// The stand-in as a program, for the SDKs that are not written in JavaScript:   node standin/serve.mjs
//   http://127.0.0.1:8401   v1 as today
//   http://127.0.0.1:8402   v1 gone, 404 with JSON
//   http://127.0.0.1:8403   v1 gone, 404 with an HTML page
//   http://127.0.0.1:8404   v1 as today, and /oauth/2026-03/ refuses JSON and empty forms, as HubSpot did
//   http://127.0.0.1:8400/take/today (or gone, gonehtml, strict)   the requests that this one got since the last question
// Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
import { createServer } from 'node:http'
import { start } from './server.mjs'

const ports = { today: 8401, gone: 8402, gonehtml: 8403, strict: 8404 }
const servers = {}
for (const [v1, port] of Object.entries(ports)) servers[v1] = await start(v1, port)

createServer((req, res) => {
  const server = servers[req.url.replace('/take/', '')]
  res.writeHead(server ? 200 : 404, { 'Content-Type': 'application/json' })
  res.end(JSON.stringify(server ? server.requests.splice(0) : null))
}).listen(8400, '127.0.0.1', () => console.log('stand-in ready'))
