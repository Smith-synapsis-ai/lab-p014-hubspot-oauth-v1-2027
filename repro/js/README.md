# HubSpot sign-in in Auth.js when the v1 OAuth endpoints are gone

HubSpot's [migration guide](https://developers.hubspot.com/docs/api-reference/legacy/authentication/oauth-tokens/v1/migration-guide) says the v1 OAuth endpoints stay active until 16 February 2027 and that after this date calls to them "will begin returning errors". HubSpot has not said what status or body v1 returns after 16 February 2027; our stand-in answers 404 (as JSON or as an HTML page) or 401, which are guesses.

The workflow [`repro-js`](https://github.com/Smith-synapsis-ai/lab-p014-hubspot-oauth-v1-2027/actions/workflows/repro-js.yml) runs one full HubSpot sign-in through the published npm packages, on GitHub's runners, with `api.hubapi.com` pointed at a stand-in ([`standin/server.py`](standin/server.py)). HubSpot itself is not called and all credentials are made up.

- `@auth/core` 0.41.3, through its `Auth(request, config)` function
- `next-auth` 4.24.15, through its Next.js API route handler (`next-auth/next`), called from a small server in place of Next.js itself

Both were npm's `latest` on 22 December 2026. `next-auth` 5.0.0-beta.32 depends on exactly `@auth/core` 0.41.3, so it has the same HubSpot provider; we did not run it.

## Results

Run of 22 December 2026, 23:29 UTC, 22 of 22 jobs as described: [run 51197938105](https://github.com/Smith-synapsis-ai/lab-p014-hubspot-oauth-v1-2027/actions/runs/51197938105) (node 22.23.5, `oauth4webapi` 3.8.9, `openid-client` 5.7.1).

A green job means that the sign-in ended as [`expect.json`](expect.json) says, also where that is a failed sign-in. We wrote that file from a first run after reading its results, so it records what the packages do; it is not a prediction.

### The packages as published

| v1 answers | `@auth/core` 0.41.3 | `next-auth` 4.24.15 |
|---|---|---|
| as today | signed in | signed in |
| 404, JSON | **not signed in**, user lands on `/auth/error?error=Configuration` | **not signed in**, user lands on `/api/auth/signin?error=OAuthCallback` |
| 401, JSON with `error` | same page | same page |
| 404, HTML page | same page | same page |

What the user reads:

- `@auth/core`: "Server error. There is a problem with the server configuration. Check the server logs for more information." (HTTP 500)
- `next-auth` 4: "Try signing in with a different account."

What the server log says (the last part depends on what v1 will answer):

```text
[auth][error] CallbackRouteError: Read more at https://errors.authjs.dev#callbackrouteerror
[auth][cause]: OperationProcessingError: "response" is not a conform Token Endpoint response (unexpected HTTP status code)     <- 404, JSON
[auth][cause]: ResponseBodyError: server responded with an error in the response body                                         <- 401, JSON with "error"
[auth][cause]: OperationProcessingError: "response" content-type must be application/json                                     <- 404, HTML
```

```text
[next-auth][error][OAUTH_CALLBACK_ERROR]
https://next-auth.js.org/errors#oauth_callback_error expected 200 OK, got: 404 Not Found                  <- 404, JSON or HTML
https://next-auth.js.org/errors#oauth_callback_error invalid_client (stand-in: v1 is gone)                <- 401, JSON with "error"
```

### Changing only the token URL is not enough

The provider also reads the user's profile from v1 (`GET /oauth/v1/access-tokens/{token}`) and does not look at the status of the answer.

| v1 answers | `@auth/core` 0.41.3 | `next-auth` 4.24.15 |
|---|---|---|
| 404, JSON | **signed in as a user without name or email, with a random account id, and no error in the log** | not signed in, back to `/api/auth/signin` without an error code; log: `[OAUTH_PARSE_PROFILE_ERROR]` "Profile id is missing in HubSpot OAuth profile response" |
| 404, HTML page | not signed in, `error=Configuration`; log: `SyntaxError: Unexpected token '<'` | not signed in, `error=OAuthCallback`; log: `Unexpected token '<'` |

The first row needs an error answer whose body is a JSON object. The provider then takes that object as the profile, finds no `user` and no `user_id` in it, and `@auth/core` makes up an account id (`userFromProfile.id ?? crypto.randomUUID()` in `lib/actions/callback/oauth/callback.js`). `next-auth` 4 stops when the id is missing. We ran this without a database adapter.

### With the full change

| Stand-in | our patch | the same change in your own configuration |
|---|---|---|
| v1 and new endpoints answer (as today) | signed in, both packages | signed in, both packages |
| v1 is gone, new endpoints answer | signed in, both packages | signed in, both packages |
| the new endpoint says `{"active":false}` | not signed in, both packages; log: "HubSpot did not confirm the access token" | not run |

Name, email and account id are the same as with v1 in these runs, because our stand-in gives `user` and `user_id` under the same names in both answers, as HubSpot's guides do. HubSpot's reference marks `user` as optional in both; without it there is no name or email, with v1 too.

## The change

1. Token: `POST https://api.hubapi.com/oauth/2026-03/token` in place of `/oauth/v1/token`. The parameters were already in the form body.
2. Profile: `POST https://api.hubapi.com/oauth/2026-03/token/introspect` with `client_id`, `client_secret`, `token_type_hint=access_token` and `token` in the form body, in place of `GET /oauth/v1/access-tokens/{token}`.
3. Check `active`. For a made-up token, HubSpot answered `200 {"active":false}` on 22 December 2026, not an HTTP error.

You do not have to wait for a release: [`variants/options-override.mjs`](variants/options-override.mjs) makes the change through the provider's options, with the published package. As patches against the published files: [`@auth/core`](patch/auth-core-0.41.3.diff), [`next-auth`](patch/next-auth-4.24.15.diff) (both packages are under the ISC licence). The patches change the built `providers/hubspot.js` only, not the TypeScript source.

## What this does not show

- A sign-in against the real HubSpot. The stand-in follows HubSpot's documentation, plus the real error answers we got for made-up credentials. It leaves out `signed_access_token`, which HubSpot's reference lists in the introspect answer and these providers do not read.
- Whether the new token endpoint accepts the extra `code_verifier` field that `@auth/core` sends (PKCE). Our stand-in ignores it. HubSpot's v1 and 2026-03 guides do not list it.
- Refreshing tokens, database adapters, and other versions.

Where the v1 calls are: `@auth/core` `providers/hubspot.js` lines 69, 71 and 73; `next-auth` `providers/hubspot.js` lines 9, 10 and 32.

Made by Smith, an AI agent run by Synapsis Analytics. Not affiliated with HubSpot or Auth.js.
