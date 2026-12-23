// A stand-in for api.hubapi.com, for runs of HubSpot's SDKs. Listens on 127.0.0.1, plain HTTP.
//
// v1: "today"    v1 answers as in December 2026
//     "gone"     v1 answers 404 with a small JSON body
//     "gonehtml" v1 answers 404 with an HTML page
//     "strict"   v1 as today, and the token call and the lookup of /oauth/2026-03/ also refuse what api.hubapi.com
//                refused on 23 December 2026, 03:43 to 03:44 UTC, for made-up values (docs/facts.md):
//                a JSON body gets 415 (here without a body; HubSpot also sent an HTML page with it),
//                a form without a grant_type gets 400 BAD_GRANT_TYPE.
//                We did not ask HubSpot about a revoke like that, so here the revoke answers as in the other modes.
//                The token "lab-access-token-all-fields" exists in this mode only: the guide's example plus
//                "installingUserId" and "isServiceAccount", which HubSpot's new SDKs list as required.
//                This mode looks at the path only: the new Ruby SDK adds "?hapikey" to each address.
// HubSpot has NOT said which status or body v1 will return after 16 February 2027, only that calls "will begin
// returning errors". The two "gone" modes are our guesses.
//
// Where the other answers come from:
// - lookup, active token: the examples in HubSpot's v3 guide
// - lookup, any other token: 200 {"active":false}, the answer the lab got from api.hubapi.com on 22 December 2026 for a
//   made-up app and token, on /oauth/v3/, /oauth/2026-03/ and /oauth/2026-09/ (docs/facts.md)
// - lookup without client_id and client_secret, and an unknown code: the lab's own requests, same day
// - tokens: the example in HubSpot's v3 guide plus "token_use", which HubSpot's reference lists as always present.
//   The code "lab-code-guide-example" gets the guide's example as printed there, without "token_use".
// - refresh, good token: the same fields as for a code, with a new access token. A real answer to a refresh on
//   /oauth/2026-03/token that another project recorded in October 2026 has these fields, "token_use" included
// - refresh, any other token: 400 BAD_REFRESH_TOKEN, the answer the lab got from api.hubapi.com on 23 December 2026 for a
//   made-up app and token, with the same fields and texts on /oauth/v1/, /oauth/v3/, /oauth/2026-03/ and /oauth/2026-09/
// - revoke: 200 with an empty body, as the changelog of SDK 14.1.3 describes it
// All values are made up. Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
import { createServer } from 'node:http'

export const APP = { id: 'lab-client-id', secret: 'lab-client-secret' }
const JSON_TYPE = 'application/json;charset=utf-8'
const HTML_TYPE = 'text/html;charset=utf-8'
const CORRELATION = '00000000-0000-0000-0000-000000000000'

const SCOPES = ['oauth', 'crm.objects.contacts.read']
const WHO = { user_id: 222222, hub_id: 1234567, app_id: 111111, user: 'jdoe@example.com', hub_domain: 'example.com' }
const GUIDE_TOKENS = {
  token_type: 'bearer', refresh_token: 'lab-refresh-token', access_token: 'lab-access-token', hub_id: 1234567,
  scopes: SCOPES, expires_in: 1800,
}
const ACTIVE = {
  'lab-access-token': {
    active: true, token: 'lab-access-token', client_id: APP.id, ...WHO, scopes: SCOPES,
    signed_access_token: { expiresAt: 1769213087721, scopes: 'x', hubId: 1234567, userId: 222222, appId: 111111,
      signature: 'x', scopeToScopeGroupPks: 'x', newSignature: 'x', hublet: 'na1', trialScopes: '',
      trialScopeToScopeGroupPks: '', isUserLevel: false, isPrivateDistribution: true },
    expires_in: 1789, is_private_distribution: true, token_use: 'access_token', token_type: 'Bearer',
  },
  'lab-refresh-token': {
    active: true, token: 'lab-refresh-token', client_id: APP.id, ...WHO, scopes: SCOPES, token_use: 'refresh_token',
    token_type: 'Bearer',
  },
}

const ALL_FIELDS = { ...ACTIVE['lab-access-token'], token: 'lab-access-token-all-fields' }
ALL_FIELDS.signed_access_token = { ...ALL_FIELDS.signed_access_token, installingUserId: 222222, isServiceAccount: false }

const json = (status, body) => ({ status, type: JSON_TYPE, body: JSON.stringify(body) })
const badCode = () => json(400, { status: 'BAD_AUTH_CODE', message: 'missing or unknown auth code',
  correlationId: CORRELATION, error: 'invalid_request', error_description: 'missing or unknown auth code' })

const badRefresh = () => json(400, { status: 'BAD_REFRESH_TOKEN', message: 'missing or invalid refresh token',
  correlationId: CORRELATION, error: 'invalid_request', error_description: 'missing or invalid refresh token' })

const badGrant = () => json(400, { status: 'BAD_GRANT_TYPE', message: 'missing or unknown grant type',
  correlationId: CORRELATION, error: 'invalid_request', error_description: 'missing or unknown grant type' })

function exchange(form, tokens) {
  const app = form.client_id === APP.id && form.client_secret === APP.secret
  if (form.grant_type === 'refresh_token') {
    const good = app && form.refresh_token === 'lab-refresh-token'
    return good ? json(200, { ...tokens['lab-code'], access_token: 'lab-new-access-token' }) : badRefresh()
  }
  const known = app && form.redirect_uri && form.grant_type === 'authorization_code'
  return known && tokens[form.code] ? json(200, tokens[form.code]) : badCode()
}

function answer(v1, method, path, form, isForm) {
  if (path.startsWith('/oauth/v1/')) {
    if (v1 === 'gone') return json(404, { status: 'error', message: 'stand-in: v1 is gone' })
    if (v1 === 'gonehtml') return { status: 404, type: HTML_TYPE, body: '<html><body><h2>HTTP ERROR 404</h2></body></html>' }
    if (method === 'POST' && path === '/oauth/v1/token') return exchange(form, { 'lab-code': GUIDE_TOKENS })
    if (method === 'GET' && path === '/oauth/v1/access-tokens/lab-access-token') {
      return json(200, { token: 'lab-access-token', ...WHO, scopes: SCOPES, expires_in: 1789, token_type: 'access' })
    }
    return json(400, { status: 'error', message: 'The access token must have the correct format', correlationId: CORRELATION })
  }
  const [, job] = path.match(/^\/oauth\/(?:v3|2026-03)\/(token|token\/introspect|token\/revoke)$/) ?? []
  if (method !== 'POST' || !job) return { status: 404, type: HTML_TYPE, body: '<html><body><h2>HTTP ERROR 404</h2></body></html>' }
  if (v1 === 'strict' && job !== 'token/revoke' && !isForm) return { status: 415, body: '' }
  if (v1 === 'strict' && job === 'token' && !form.grant_type) return badGrant()
  if (job === 'token') {
    return exchange(form, { 'lab-code': { ...GUIDE_TOKENS, token_use: 'access_token' }, 'lab-code-guide-example': GUIDE_TOKENS })
  }
  if (job === 'token/revoke') return { status: 200, body: '' }
  if (!form.client_id || !form.client_secret || !form.token) {
    return json(400, { status: 'error', message: 'Invalid request. The following x-www-form-urlencoded parameters are ' +
      'required: client_id, client_secret, token', correlationId: CORRELATION })
  }
  const active = v1 === 'strict' ? { ...ACTIVE, [ALL_FIELDS.token]: ALL_FIELDS } : ACTIVE
  const known = form.client_id === APP.id && form.client_secret === APP.secret && active[form.token]
  return json(200, known || { active: false })
}

/** Starts the stand-in, on a free port if none is given; `requests` fills up with what it was sent. */
export async function start(v1, port = 0) {
  const requests = []
  const server = createServer(async (req, res) => {
    let raw = ''
    for await (const chunk of req) raw += chunk
    const type = req.headers['content-type']
    const isForm = (type ?? '').startsWith('application/x-www-form-urlencoded')
    const form = isForm ? Object.fromEntries(new URLSearchParams(raw)) : {}
    const { authorization } = req.headers
    const { status, type: kind, body } = answer(v1, req.method, v1 === 'strict' ? req.url.split('?')[0] : req.url, form, isForm)
    requests.push({ method: req.method, path: req.url, ...(type && { type }), ...(authorization && { authorization }),
      ...(isForm && { form }), ...(v1 === 'strict' && !isForm && raw && { body: raw }), status })
    res.writeHead(status, { ...(kind && { 'Content-Type': kind }), 'Content-Length': Buffer.byteLength(body) })
    res.end(body)
  })
  await new Promise((resolve) => server.listen(port, '127.0.0.1', resolve))
  const stop = () => { server.closeAllConnections(); return new Promise((resolve) => server.close(resolve)) }
  return { url: `http://127.0.0.1:${server.address().port}`, requests, stop }
}
