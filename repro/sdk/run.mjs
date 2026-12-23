// Calls the OAuth methods of HubSpot's Node SDK against the stand-in and compares each result, and the request the SDK
// sent, with expect.json.   node run.mjs 14.1.3   (or 14.1.1)
// Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { isDeepStrictEqual } from 'node:util'
import { APP, start } from './standin/server.mjs'

const version = process.argv[2]
const require = createRequire(import.meta.url)
const name = version === '14.1.3' ? '@hubspot/api-client' : `api-client-${version}`
const installed = JSON.parse(readFileSync(new URL(`node_modules/${name}/package.json`, import.meta.url)))
if (installed.name !== '@hubspot/api-client' || installed.version !== version) {
  throw new Error(`wanted @hubspot/api-client ${version}, found ${installed.name} ${installed.version}`)
}
const { Client } = require(name)

const REDIRECT = 'https://app.example.com/callback'
const getToken = (code) => (c) => c.oauth.v3.advancedApi.getToken(undefined, undefined, undefined, APP.id, APP.secret,
  code, undefined, 'authorization_code', REDIRECT)
const refresh = (token) => (c) => c.oauth.v3.advancedApi.getToken(undefined, undefined, undefined, APP.id, APP.secret,
  undefined, undefined, 'refresh_token', undefined, token)
const lookup = (token, hint, secret = APP.secret) => (c) =>
  c.oauth.v3.advancedApi.introspectToken(APP.id, secret, token, hint)
const oldLookup = (c) => c.oauth.accessTokensApi.get('lab-access-token')
const oldExchange = (c) => c.oauth.tokensApi.create('authorization_code', 'lab-code', REDIRECT, APP.id, APP.secret)
const oldRefresh = (c) => c.oauth.tokensApi.create('refresh_token', undefined, undefined, APP.id, APP.secret,
  'lab-refresh-token')

/** The way around: the SDK's own apiRequest, which returns the answer as it came. */
const rawLookup = (token) => async (c) => {
  const response = await c.apiRequest({
    method: 'POST',
    path: '/oauth/2026-03/token/introspect',
    defaultJson: false,
    body: new URLSearchParams({ client_id: APP.id, client_secret: APP.secret, token, token_type_hint: 'access_token' }),
  })
  return { status: response.status, body: await response.json() }
}

const cases = {
  // the new client, oauth.v3
  'introspectToken, active access token': ['today', lookup('lab-access-token', 'access_token')],
  'introspectToken, active refresh token': ['today', lookup('lab-refresh-token', 'refresh_token')],
  'introspectToken, {"active":false}': ['today', lookup('made-up-token', 'access_token')],
  'introspectTokenWithHttpInfo, {"active":false}': ['today', (c) =>
    c.oauth.v3.advancedApi.introspectTokenWithHttpInfo(APP.id, APP.secret, 'made-up-token', 'access_token')],
  'introspectToken, no client secret': ['today', (c) =>
    c.oauth.v3.advancedApi.introspectToken(APP.id, undefined, 'lab-access-token', 'access_token')],
  'getToken, good code': ['today', getToken('lab-code')],
  'getToken, unknown code': ['today', getToken('made-up-code')],
  'getToken, good refresh token': ['today', refresh('lab-refresh-token')],
  'getToken, unknown refresh token': ['today', refresh('made-up-token')],
  'getToken, answer without token_use': ['today', getToken('lab-code-guide-example')],
  'revokeToken': ['today', (c) =>
    c.oauth.v3.advancedApi.revokeToken(APP.id, APP.secret, 'lab-refresh-token', 'refresh_token')],
  // the way around
  'apiRequest lookup, active access token': ['today', rawLookup('lab-access-token')],
  'apiRequest lookup, {"active":false}': ['today', rawLookup('made-up-token')],
  // the old client, on v1
  'accessTokensApi.get, v1 as today': ['today', oldLookup],
  'accessTokensApi.get, v1 gone (404, JSON)': ['gone', oldLookup],
  'accessTokensApi.get, v1 gone (404, HTML)': ['gonehtml', oldLookup],
  'tokensApi.create, v1 as today': ['today', oldExchange],
  'tokensApi.create, v1 gone (404, JSON)': ['gone', oldExchange],
  'tokensApi.create, refresh, v1 as today': ['today', oldRefresh],
  'tokensApi.create, refresh, v1 gone (404, JSON)': ['gone', oldRefresh],
}

function describeError(e) {
  // An ApiException's message ends with the answer's headers; those are the stand-in's, so they are left out here.
  const message = e.message.replace(/\nHeaders: [^]*$/, '\nHeaders: …')
  const at = /node_modules\/[^)\n]*?\/(lib\/[^)\n]+):\d+\)?\n/.exec(e.stack)?.[1]
  return { threw: e.constructor.name, message, ...(e.code === undefined ? { at } : { code: e.code }) }
}

const seen = {}
for (const [title, [v1, call]] of Object.entries(cases)) {
  const standin = await start(v1)
  let result
  try {
    const value = await call(new Client({ basePath: standin.url }))
    result = value === undefined ? { returned: 'undefined' } : { returned: value.constructor.name, value }
  } catch (e) {
    console.log(`\n--- ${title}\n${e.stack}`)
    result = describeError(e)
  }
  await standin.stop()
  seen[title] = JSON.parse(JSON.stringify({ requests: standin.requests, result }))
}

const all = JSON.parse(readFileSync(new URL('expect.json', import.meta.url)))
const expected = { ...all.both, ...all[version] }
console.log(`\n=== results, @hubspot/api-client ${version}, node ${process.version}\n${JSON.stringify(seen, null, 2)}\n`)
let wrong = 0
for (const title of new Set([...Object.keys(expected), ...Object.keys(seen)])) {
  const ok = isDeepStrictEqual(seen[title], expected[title])
  if (!ok) wrong += 1
  console.log(`${ok ? 'as expected' : 'DIFFERENT  '}  ${title}`)
  if (!ok) console.log(`  expected ${JSON.stringify(expected[title])}\n  seen     ${JSON.stringify(seen[title])}`)
}
console.log(`\n${Object.keys(seen).length} cases, ${wrong} different from expect.json`)
process.exit(wrong ? 1 : 0)
