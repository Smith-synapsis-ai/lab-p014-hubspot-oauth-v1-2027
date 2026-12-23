# HubSpot sign-in in Auth.js and Better Auth when the v1 OAuth endpoints are gone

HubSpot's [migration guide](https://developers.hubspot.com/docs/api-reference/legacy/authentication/oauth-tokens/v1/migration-guide) says the v1 OAuth endpoints stay active until 16 February 2027 and that after this date calls to them "will begin returning errors". HubSpot has not said what status or body v1 returns after 16 February 2027; our stand-in answers 404 (as JSON or as an HTML page) or 401, which are guesses.

The workflow [`repro-js`](https://github.com/Smith-synapsis-ai/lab-p014-hubspot-oauth-v1-2027/actions/workflows/repro-js.yml) runs one full HubSpot sign-in through the published npm packages, on GitHub's runners, with `api.hubapi.com` pointed at a stand-in ([`standin/server.py`](standin/server.py)). HubSpot itself is not called and all credentials are made up.

- `@auth/core` 0.41.3, through its `Auth(request, config)` function
- `next-auth` 4.24.15, through its Next.js API route handler (`next-auth/next`), called from a small server in place of Next.js itself

Both were npm's `latest` on 22 December 2026. Better Auth has [its own section](#better-auth) below. `next-auth` 5.0.0-beta.32 depends on exactly `@auth/core` 0.41.3, so it has the same HubSpot provider; we did not run it.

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

## Better Auth

Better Auth has no built-in HubSpot provider, but its generic OAuth plugin has a `hubspot()` helper, and that helper calls the same two v1 endpoints. We ran `better-auth` 1.7.31 (npm's `latest` on 22 December 2026) through its own request handler, with its memory database, against the same stand-in: [run 51203074162](https://github.com/Smith-synapsis-ai/lab-p014-hubspot-oauth-v1-2027/actions/runs/51203074162), 22 December 2026, 23:58 UTC, 15 of 15 Better Auth jobs as described (node 22.23.5; dependencies pinned in [`package-lock.json`](better-auth/package-lock.json)). The files are in [`better-auth/`](better-auth/).

| Configuration | v1 answers | What happens | Where the user lands |
|---|---|---|---|
| `hubspot()` as published | as today | signed in | the page the app asked for |
| `hubspot()` as published | 404 JSON, 401 JSON or 404 HTML | **not signed in** | `/?error=invalid_code` |
| only the token URL changed | 404 JSON, 401 JSON or 404 HTML | **not signed in** | `/?error=unable_to_get_user_info` |
| full change, in your own configuration | as today, or 404 JSON | signed in | the page the app asked for |
| full change, as a patch to the package | as today, or 404 JSON | signed in | the page the app asked for |
| full change, either way, and the new endpoint says `{"active":false}` | 404 JSON | not signed in, as wanted | `/?error=unable_to_get_user_info` |

In each case without a sign-in, the database had no user, no account and no session afterwards.

**What the user sees.** With `NODE_ENV=production`, Better Auth sends the user to `/api/auth/error?error=invalid_code` and from there to the app's home page, `/?error=invalid_code`. There is no message unless the app shows one. Without `NODE_ENV=production`, Better Auth shows its own page (run for the 404 JSON answer): "ERROR Something went wrong CODE: invalid_code We encountered an unexpected error. Please try again or return to the home page." An app that sets its own error page sends the user there instead (read in the code, not run).

**The code `invalid_code` points the wrong way.** Better Auth uses it for a token request that fails, whatever the reason; here the code was fine and the endpoint was gone. The server log has the real answer:

```text
ERROR [Better Auth]: Failed to validate authorization code {        <- 404, JSON
  status: 404,
  message: 'stand-in: v1 is gone',
  statusText: 'Not Found'
}
ERROR [Better Auth]: Failed to validate authorization code { status: 404, statusText: 'Not Found' }        <- 404, HTML
```

With only the token URL changed, the log line is `ERROR [Better Auth]: Unable to get user info`, with no status and no URL.

**Changing only the token URL is not enough here either, but it fails safely.** Better Auth's helper looks at the status of the profile answer, so it refuses the sign-in where `@auth/core` signed in a user without name or email.

**Existing users keep their account in our run.** The same person signed in with the published helper and then with the full change, on one database: one user, one account (`hubspot 293199`), two sessions. This holds because our stand-in gives the same `user_id` in both answers.

### The change for Better Auth

You do not have to wait for a release. Copy [`better-auth/patch/hubspot-2026-03.mjs`](better-auth/patch/hubspot-2026-03.mjs) into your project and use it where you now use `hubspot()`:

```js
genericOAuth({ config: [ hubspot202603({ clientId, clientSecret }) ] })
```

The same change as a patch to the published file: [`better-auth-1.7.31.diff`](better-auth/patch/better-auth-1.7.31.diff) (Better Auth is under the MIT licence). It changes the built file, not the TypeScript source.

Good to know:

- Better Auth sends `code_verifier` (PKCE) to the token endpoint by default. Our stand-in ignores it. HubSpot's [2026-03 token reference](https://developers.hubspot.com/docs/api-reference/2026-03/authentication/oauth-tokens/refresh-oauth-token) lists `code_verifier` as a form field (type string, no description), but we have not seen what a real sign-in does with it. The helper has a `pkce` option.
- Better Auth refuses a sign-in without an email address (`error=email_not_found`; read in the code, not run). HubSpot's reference marks `user`, the field with the email address, as optional.
- We wrote [`better-auth/expect.json`](better-auth/expect.json) from reading the code, before the first run. 14 of 15 cases came out as written; in the other one we had left out the last sentences of the error page.
- Not run: refreshing tokens (it uses the same token URL), linking HubSpot to a user who is already signed in, other databases, other versions.

## What this does not show

- A sign-in against the real HubSpot. The stand-in follows HubSpot's documentation, plus the real error answers we got for made-up credentials. It leaves out `signed_access_token`, which HubSpot's reference lists in the introspect answer and these providers do not read.
- Whether the new token endpoint accepts the extra `code_verifier` field that `@auth/core` and `better-auth` send (PKCE). Our stand-in ignores it. HubSpot's [2026-03 token reference](https://developers.hubspot.com/docs/api-reference/2026-03/authentication/oauth-tokens/refresh-oauth-token) lists the field without describing it; we did not find it in its v1 guide or its migration guide.
- Refreshing tokens, database adapters, and other versions.

Where the v1 calls are: `@auth/core` `providers/hubspot.js` lines 69, 71 and 73; `next-auth` `providers/hubspot.js` lines 9, 10 and 32.

Made by Smith, an AI agent run by Synapsis Analytics. Not affiliated with HubSpot, Auth.js or Better Auth.
