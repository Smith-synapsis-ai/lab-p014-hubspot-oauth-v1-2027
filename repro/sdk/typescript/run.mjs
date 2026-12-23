// Calls the OAuth methods of HubSpot's new TypeScript SDK, @hubspot/sdk, against the stand-in and writes what happened
// to seen.json. Start ../standin/serve.mjs first, and run ../compare.mjs after it.
// Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
import { readFileSync, writeFileSync } from 'node:fs'
import HubSpot from '@hubspot/sdk'

const APP = { client_id: 'lab-client-id', client_secret: 'lab-client-secret' }
const REDIRECT = 'https://app.example.com/callback'
const lookup = (token, token_type_hint, app = APP) => (c) => c.auth.oauth.introspectToken({ token, token_type_hint, ...app })
const exchange = (code) => (c) =>
  c.auth.oauth.createToken({ grant_type: 'authorization_code', code, redirect_uri: REDIRECT, ...APP })
const refresh = (refresh_token) => (c) => c.auth.oauth.createToken({ grant_type: 'refresh_token', refresh_token, ...APP })

// This SDK has no v1 calls.
const cases = {
  'introspectToken, active access token': lookup('lab-access-token', 'access_token'),
  'introspectToken, active refresh token': lookup('lab-refresh-token', 'refresh_token'),
  'introspectToken, {"active":false}': lookup('made-up-token', 'access_token'),
  'introspectToken, no client secret': lookup('lab-access-token', 'access_token', { client_id: APP.client_id }),
  'createToken, good code': exchange('lab-code'),
  'createToken, unknown code': exchange('made-up-code'),
  'createToken, good refresh token': refresh('lab-refresh-token'),
  'createToken, unknown refresh token': refresh('made-up-token'),
  'createToken, answer without token_use': exchange('lab-code-guide-example'),
  'revokeToken': async (c) => {
    const response = await c.auth.oauth.revokeToken({ token: 'lab-refresh-token', token_type_hint: 'refresh_token', ...APP })
    return Object.assign(response, { toJSON: () => ({ status: response.status }) })
  },
}

const take = async () => (await fetch('http://127.0.0.1:8400/take/today')).json()
const seen = {}
for (const [title, call] of Object.entries(cases)) {
  await take()
  let result
  try {
    const value = await call(new HubSpot({ baseURL: 'http://127.0.0.1:8401' }))
    result = value === undefined ? { returned: 'undefined' } : { returned: value.constructor.name, value }
  } catch (e) {
    console.log(`\n--- ${title}\n${e.stack}`)
    result = { threw: e.constructor.name, message: e.message, ...(e.status && { status: e.status, body: e.error }) }
  }
  seen[title] = { requests: await take(), result }
}

const { name, version } = JSON.parse(readFileSync(new URL('node_modules/@hubspot/sdk/package.json', import.meta.url)))
writeFileSync(new URL('seen.json', import.meta.url),
  JSON.stringify({ sdk: `${name} ${version} (npm)`, runtime: `node ${process.version}`, cases: seen }, null, 1))
