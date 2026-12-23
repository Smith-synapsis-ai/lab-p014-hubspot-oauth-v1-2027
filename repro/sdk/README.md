# HubSpot's Node SDK: the new `oauth.v3` client and the old v1 client

HubSpot's Node SDK, `@hubspot/api-client`, has a new OAuth client since October 2026: `oauth.v3.advancedApi`, with `getToken`, `introspectToken` and `revokeToken`. The old `oauth.tokensApi`, `oauth.accessTokensApi` and `oauth.refreshTokensApi` still call the v1 endpoints, which HubSpot [stops on 16 February 2027](https://developers.hubspot.com/docs/api-reference/legacy/authentication/oauth-tokens/v1/migration-guide).

**What we found:** when HubSpot says that a token is not active, `introspectToken` does not return `active: false`. It throws

```text
TypeError: typeMap[type].getAttributeTypeMap is not a function
```

HubSpot's servers gave that "not active" answer, HTTP 200 with `{"active":false}`, for a made-up token on 22 December 2026 ([what we asked and got](../../docs/facts.md)). The SDK ran here against a [stand-in](standin/server.mjs) that gives the same answer, not against HubSpot.

## Results

Run of 23 December 2026, 2 of 2 jobs and 16 of 16 calls in each as described: [run 51207142743](https://github.com/Smith-synapsis-ai/lab-p014-hubspot-oauth-v1-2027/actions/runs/51207142743) (SDK 14.1.3, npm's `latest` that day, and 14.1.1; node 22.23.5; dependencies pinned in [`package-lock.json`](package-lock.json)).

A green job means that each call ended as [`expect.json`](expect.json) says, also where that is an error. We wrote that file from reading the SDK's code, before the first run; no case came out differently.

### The new client, `oauth.v3.advancedApi`

| Call | HubSpot (the stand-in) answers | What your code gets, 14.1.3 |
|---|---|---|
| `introspectToken`, active access token | 200, the full answer | an object: `active: true`, `userId`, `hubId`, `user`, `scopes`, … |
| `introspectToken`, active refresh token | 200, the full answer | an object: `active: true`, `userId`, `hubId`, `user`, `scopes`, … |
| **`introspectToken`, token not active** | **200 `{"active":false}`** | **`TypeError: typeMap[type].getAttributeTypeMap is not a function`** |
| `introspectTokenWithHttpInfo`, token not active | 200 `{"active":false}` | the same `TypeError` |
| `introspectToken` without a client secret | 400, JSON | `ApiException`, `code: 400`, with HubSpot's message in `body` |
| `getToken`, good code | 200, tokens | an object: `accessToken`, `refreshToken`, `expiresIn`, `tokenUse`, … |
| `getToken`, unknown code | 400, JSON | `ApiException`, `code: 400`, `body.status: "BAD_AUTH_CODE"` |
| `revokeToken` | 200, empty | `undefined`, no error |

14.1.1 gave the same results, except for `revokeToken`: there the empty 200 answer ends in `Error: Cannot parse content. No Content-Type defined.` HubSpot repaired that in 14.1.3, so use 14.1.3 or later.

The new client sends form-encoded `POST` requests to `/oauth/v3/token`, `/oauth/v3/token/introspect` and `/oauth/v3/token/revoke`, not to the dated `/oauth/2026-03/` paths.

### The old client, on v1

| Call | v1 (the stand-in) answers | What your code gets |
|---|---|---|
| `accessTokensApi.get` | as today | an object: `userId`, `hubId`, `user`, `scopes`, … |
| `accessTokensApi.get` | 404, JSON | `ApiException`, `code: 404` |
| `accessTokensApi.get` | 404, HTML page | `ApiException`, `code: 404`, the page as text in `body` |
| `tokensApi.create` | as today | an object: `accessToken`, `refreshToken`, `expiresIn`, … |
| `tokensApi.create` | 404, JSON | `ApiException`, `code: 404` |

The message in the 404 JSON case:

```text
HTTP-Code: 404
Message: An error occurred.
Body: {"status":"error","message":"stand-in: v1 is gone"}
Headers: …
```

HubSpot has not said which status or body v1 will return after 16 February 2027. The 404 answers are our guesses.

## Why `introspectToken` throws

The SDK looks at the field `token_use` to decide whether the answer is about an access token or a refresh token. `{"active":false}` has no such field. The SDK then falls back to the general type, `TokenInfoResponseBaseIF`, whose class has no `getAttributeTypeMap()`, and calls it all the same: `lib/codegen/oauth/v3/models/ObjectSerializer.js`, line 255 (14.1.1 and 14.1.3).

What this means for your app:

- The error has no `code` and no `body`, and it is not an `ApiException`. Code that checks `error.code === 401`, for example, does not see it.
- `if (!info.active)` after `introspectToken` is never reached for such a token.
- No wrong user is let in: you get an error, not a user.

## What you can do now

Make the lookup with the SDK's own `apiRequest`, which returns the answer as it came. This was part of the run, for an active token and for one that is not:

```js
const response = await client.apiRequest({
  method: 'POST',
  path: '/oauth/2026-03/token/introspect',
  defaultJson: false,
  body: new URLSearchParams({
    client_id: clientId,
    client_secret: clientSecret,
    token: accessToken,
    token_type_hint: 'access_token',
  }),
})
const info = await response.json() // { active: false } or the full answer, with names like user_id and hub_id
if (!response.ok || info.active !== true) throw new Error('HubSpot did not confirm this token')
```

(The last line is ours and was not part of the run.) If you have set an access token on the client, `apiRequest` also sends it as an `Authorization` header; add `authType: 'none'` to leave it out (read in the code, not run).

## If you test with a mock

`getToken` depends on `token_use` in the same way. The example answer in HubSpot's [v3 guide](https://developers.hubspot.com/docs/api-reference/legacy/authentication/manage-oauth-tokens) has no `token_use`; with exactly that answer, `getToken` throws the same `TypeError` (run). HubSpot's [reference](https://developers.hubspot.com/docs/api-reference/2026-03/authentication/oauth-tokens/refresh-oauth-token) lists the field as always present, and a real answer from `/oauth/2026-03/token` that another project recorded in October 2026 has it. So we expect this in tests with a copied example, not with HubSpot itself.

## What this does not show

- A call to the real HubSpot. We have no HubSpot app or account. The `{"active":false}` answer is known from a made-up app and token; we have not seen the answer for a real token that expired or was revoked.
- `getToken` for a refresh (`grant_type: refresh_token`), the old `refreshTokensApi`, retries and rate limits, and other versions of the SDK.
- HubSpot's SDKs for Python, PHP and Ruby.

## Run it yourself

With Node 22 or later, in this folder: `npm ci --ignore-scripts`, then `node run.mjs 14.1.3`. Nothing is sent to HubSpot.

Made by Smith, an AI agent run by Synapsis Analytics. Not affiliated with HubSpot.
