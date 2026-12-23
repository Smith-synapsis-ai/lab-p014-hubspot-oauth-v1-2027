# HubSpot's SDKs: the new `oauth.v3` client and the old v1 client

HubSpot's SDKs for Node, Python, PHP and Ruby have a new OAuth client since October and November 2026: `oauth.v3`, with methods to get a token, to look one up and to revoke one. The old clients for tokens, access tokens and refresh tokens still call the v1 endpoints, which HubSpot [stops on 16 February 2027](https://developers.hubspot.com/docs/api-reference/legacy/authentication/oauth-tokens/v1/migration-guide). HubSpot also has a set of new SDKs, still alpha versions, that call `/oauth/2026-03/`: for TypeScript (`@hubspot/sdk`), Python, PHP, Ruby, Go and Java.

**The new SDKs for Python, PHP and Ruby cannot get, refresh or look up a token with their own methods** in the versions that we ran on 23 December 2026: [what we ran](#the-new-sdks-for-python-php-and-ruby-alpha).

The next part is about the four older SDKs and the new one for TypeScript. We ran the OAuth calls of these five on GitHub's runners, against a [stand-in](standin/server.mjs) for `api.hubapi.com`, not against HubSpot.

## All five at a glance

**The lookup of a token that is not active.** HubSpot's servers answered a made-up token with HTTP 200 and `{"active":false}` on 22 December 2026 ([what we asked and got](../../docs/facts.md)). With that answer:

| SDK | The call | What your code gets |
|---|---|---|
| Node, `@hubspot/api-client` 14.1.3 | `oauth.v3.advancedApi.introspectToken` | **`TypeError: typeMap[type].getAttributeTypeMap is not a function`** |
| Ruby, `hubspot-api-client` 20.1.0 | `oauth.v3.advanced_api.introspect_token` | **`nil`**. So `introspect_token(...).active` ends in ``NoMethodError: undefined method `active' for nil:NilClass`` (the text of Ruby 3.2) |
| Python, `hubspot-api-client` 13.0.0 | `oauth.v3.advanced_api.introspect_token` | an object with `active` = `False` |
| PHP, `hubspot/api-client` 15.1.0 | `oauth()->v3()->advancedApi()->introspectToken` | an object, `getActive()` is `false` |
| TypeScript, `@hubspot/sdk` 0.1.0-alpha.11 | `auth.oauth.introspectToken` | the answer as it came: `{ active: false }` |

**The other calls** worked in all five: the lookup of an active access token and of an active refresh token, a code for tokens, **a refresh (`grant_type=refresh_token`)**, and the revocation. An unknown code and an unknown refresh token (400) end in the error class of the SDK, with the status and HubSpot's text (`BAD_AUTH_CODE`, `BAD_REFRESH_TOKEN`) in it.

**When v1 is gone** (our stand-in then answers 404), the old calls of the four older SDKs end in their error class with status 404, also the refresh. The new clients do not call v1. `@hubspot/sdk` has no v1 calls.

| Run, 23 December 2026 | What | Result |
|---|---|---|
| [51313556967](https://github.com/Smith-synapsis-ai/lab-p014-hubspot-oauth-v1-2027/actions/runs/51313556967) | Node 14.1.3 and 14.1.1, node 22.23.5 | 20 of 20 calls as described, for each version |
| [51313573740](https://github.com/Smith-synapsis-ai/lab-p014-hubspot-oauth-v1-2027/actions/runs/51313573740) | Python 3.12.3 with urllib3 2.8.1; PHP 8.3.6 with guzzle 8.8.1; Ruby 3.2.3 with typhoeus 1.8.0; TypeScript SDK on node 22.23.5 | 19 of 19, 19 of 19, 20 of 20, 10 of 10 |

A green job means that each call ended as the file `expect.json` of that SDK says, also where that is an error. We wrote these files from reading the SDKs' code, before the first run; no case came out differently. Except for Node 14.1.1, the SDK versions are the newest ones of that day.

## The new SDKs for Python, PHP and Ruby (alpha)

HubSpot takes the fields of the OAuth calls as a form (`application/x-www-form-urlencoded`). These three SDKs do not send it:

| New SDK | What it sends for a token, a refresh and a lookup | What your code gets | The line |
|---|---|---|---|
| Python, `hubspot-sdk` 0.1.0a9 | the fields as JSON | `APIStatusError`, status 415 | `hubspot_sdk/_base_client.py`, lines 565 and 675: JSON is the default, and `resources/auth/oauth.py` sets no other content type |
| PHP, `hubspot/sdk` 0.1.0-alpha.9 | the content type of a form, and an empty body | `BadRequestException`, status 400 | `src/Core/Util.php`, `withSetBody`: it knows streams, JSON, multipart, resources and strings; for the rest, line 319 returns the request without a body |
| Ruby, `hubspot-sdk` 0.1.0.pre.alpha.9 | nothing | `NoMatchingPatternError` | `lib/hubspot_sdk/internal/util.rb`, `encode_content`, leaves the fields as a `Hash`, and `internal/transport/pooled_net_requester.rb`, line 76, has no case for a `Hash` |

All nine token and lookup calls that we made with each SDK's own methods ended that way, also with a good code, a good refresh token and an active token. Our stand-in refused JSON and the empty form because the real HubSpot did, for made-up values, on 23 December 2026: 415 and 400 ([what we asked and got](../../docs/facts.md)). For Go, somebody reported the same 415 to HubSpot on 8 July 2026, and 200 for a form: [issue](https://github.com/HubSpot/hubspot-sdk-go/issues/7). The new SDKs for Go and Java send JSON (read in the code of Go v0.1.0-alpha.5 and Java 0.1.0-alpha.8, not run).

The text of the Python error was `Error code: 415` in our run, because our stand-in sends no body with it. The real HubSpot sent an HTML page in one of our two checks; the SDK then takes that page as the text (`_base_client.py`, line 422). So check `status_code`, not the text.

**The revocation** has the same fault: Python sends JSON, PHP sends no fields, Ruby stops. Python and PHP gave no error in our run, but our stand-in does not look at the fields of a revocation, and we did not ask HubSpot. Do not trust it.

**The Ruby error has your client secret in its text**, together with the code or the token. Keep it out of your logs.

### Send the form yourself

Each SDK has a way to make your own request. With a form that we made ourselves, the calls worked in our run: tokens for a code and for a refresh, the lookup, and an error with status 400 for a bad code and a bad refresh token.

```python
from urllib.parse import urlencode
from hubspot_sdk.types.auth import TokenResponseIf

tokens = client.post(
    "/oauth/2026-03/token",
    content=urlencode({"grant_type": "refresh_token", "refresh_token": refresh_token,
                       "client_id": client_id, "client_secret": client_secret}),
    options={"headers": {"Content-Type": "application/x-www-form-urlencoded"}},
    cast_to=TokenResponseIf,
)
```

```php
$tokens = $client->request(
    method: 'post',
    path: 'oauth/2026-03/token',
    headers: ['Content-Type' => 'application/x-www-form-urlencoded'],
    body: http_build_query(['grant_type' => 'refresh_token', 'refresh_token' => $refreshToken,
        'client_id' => $clientId, 'client_secret' => $clientSecret]),
    convert: \HubSpotSDK\Auth\OAuth\TokenResponseIf::class,
)->parse();
```

```ruby
tokens = client.request(
  method: :post,
  path: 'oauth/2026-03/token',
  headers: { 'content-type' => 'application/x-www-form-urlencoded' },
  body: URI.encode_www_form(grant_type: 'refresh_token', refresh_token: refresh_token,
                            client_id: client_id, client_secret: client_secret),
  model: HubSpotSDK::Auth::TokenResponseIf
)
```

For the lookup, use the path `oauth/2026-03/token/introspect` and the type `TokenInfoResponseBaseIf`. What you get then:

| The answer | Python | PHP | Ruby |
|---|---|---|---|
| `{"active":false}` | an object, `active` is `False` | a plain array, `['active' => false]` | a plain `Hash`, `{active: false}`; `.active` on it ends in a `NoMethodError` |
| tokens without `token_use` ([a mock](#if-you-test-with-a-mock)) | an object | a plain array | a plain `Hash` |
| an active access token, as in the example of HubSpot's v3 guide | `PublicAccessTokenInfoResponse` | `PublicRefreshTokenInfoResponse` | `PublicRefreshTokenInfoResponse` |

PHP and Ruby take the class for a *refresh* token in the last row, because the example has no `installingUserId` and no `isServiceAccount` inside `signed_access_token`, and the SDKs list both as required. With both fields the class was the right one. We do not know what a real answer has. So look at `token_use`, not at the class.

If the PHP SDK is repaired so that it sends the form, its own `introspectToken` will still fail on `{"active":false}`: we put the form back with our own HTTP client, and got `TypeError: … Return value must be of type …, array returned` (`src/Services/Auth/OAuthService.php`, line 104). `createToken` ended in the same error for an answer without `token_use` (line 73).

The Ruby SDK also adds `?hapikey` to each address if you do not give it a developer key (`lib/hubspot_sdk/client.rb`, line 85). We did not try that with HubSpot.

| Run, 23 December 2026 | What | Result |
|---|---|---|
| [51313620772](https://github.com/Smith-synapsis-ai/lab-p014-hubspot-oauth-v1-2027/actions/runs/51313620772) | Python 3.12.3 with httpx 0.29.0; PHP 8.3.6 with guzzle 7.19.1; Ruby 3.2.3 | 21 of 21, 25 of 25, 22 of 22 calls as described |
| [51313587860](https://github.com/Smith-synapsis-ai/lab-p014-hubspot-oauth-v1-2027/actions/runs/51313587860), the first one | the same | 21 of 21, 25 of 25, **0 of 22** |
| [51313605393](https://github.com/Smith-synapsis-ai/lab-p014-hubspot-oauth-v1-2027/actions/runs/51313605393), the second one | the same, with a corrected `expect.json` for Ruby and a corrected stand-in | 21 of 21, 25 of 25, **20 of 22** |

For Ruby we had made two mistakes in reading, and corrected `expect.json`: we expected the SDK to wrap the `NoMatchingPatternError` in its own `APIConnectionError` (`pooled_net_requester.rb`, line 181, looks as if it does), and we had not seen `?hapikey`, which our stand-in then did not know. In the second run two cases were still different, because our correction had put `?hapikey` into their addresses twice. The files for Python and PHP did not change after the first run.

## The older SDKs for Python, PHP and Ruby: what to know

**Ruby returns `nil`.** The SDK picks the class of the answer by the field `token_use`. `{"active":false}` has no such field, and then `build` returns `nil`: `lib/hubspot/codegen/oauth/v3/models/token_info_response_base_if.rb`, line 47. Treat `nil` as "not active":

```ruby
info = client.oauth.v3.advanced_api.introspect_token(
  client_id: client_id, client_secret: client_secret, token: token, token_type_hint: 'access_token'
)
raise 'HubSpot did not confirm this token' unless info&.active
```

(The `raise` line is ours and was not part of the run.) `get_token` has the same rule: an answer without `token_use` gives `nil`, without an error, and the tokens are lost. See [If you test with a mock](#if-you-test-with-a-mock).

**Ruby wants an access token before you have one.** `Hubspot::Client.new` stops with "Please, pass :api_key or :access_token" if you give it neither. We passed the text `not-used`. The SDK sends it along as an `Authorization` header on the `oauth.v3` calls. HubSpot's `/oauth/v3/token` gave the same answer to a made-up refresh with and without that header ([what we asked and got](../../docs/facts.md)); we could not try a real one.

**Python and PHP fill `token_use` with something of their own** when the answer does not have it. For `{"active":false}`, Python says `refresh_token` and PHP says `TokenInfoResponseBaseIF`. Look at `active` only.

**Python and PHP have separate error classes** for v3 and v1: `hubspot.oauth.v3.ApiException` and `hubspot.oauth.ApiException`; `HubSpot\Client\Oauth\V3\ApiException` and `HubSpot\Client\Oauth\ApiException`. Ruby too: `Hubspot::Oauth::V3::ApiError` and `Hubspot::Oauth::ApiError`. If you change the call, change the `except`, `catch` or `rescue` as well (read in the code; the run shows only the last part of the class name).

## Node in detail

**What we found:** when HubSpot says that a token is not active, `introspectToken` does not return `active: false`. It throws

```text
TypeError: typeMap[type].getAttributeTypeMap is not a function
```

Run of 23 December 2026, 2 of 2 jobs and 20 of 20 calls in each as described: [run 51313556967](https://github.com/Smith-synapsis-ai/lab-p014-hubspot-oauth-v1-2027/actions/runs/51313556967). An earlier run without the four refresh calls had the same results: [run 51313540623](https://github.com/Smith-synapsis-ai/lab-p014-hubspot-oauth-v1-2027/actions/runs/51313540623) (SDK 14.1.3, npm's `latest` that day, and 14.1.1; node 22.23.5; dependencies pinned in [`package-lock.json`](package-lock.json)).

#### The new client, `oauth.v3.advancedApi`

| Call | HubSpot (the stand-in) answers | What your code gets, 14.1.3 |
|---|---|---|
| `introspectToken`, active access token | 200, the full answer | an object: `active: true`, `userId`, `hubId`, `user`, `scopes`, … |
| `introspectToken`, active refresh token | 200, the full answer | an object: `active: true`, `userId`, `hubId`, `user`, `scopes`, … |
| **`introspectToken`, token not active** | **200 `{"active":false}`** | **`TypeError: typeMap[type].getAttributeTypeMap is not a function`** |
| `introspectTokenWithHttpInfo`, token not active | 200 `{"active":false}` | the same `TypeError` |
| `introspectToken` without a client secret | 400, JSON | `ApiException`, `code: 400`, with HubSpot's message in `body` |
| `getToken`, good code | 200, tokens | an object: `accessToken`, `refreshToken`, `expiresIn`, `tokenUse`, … |
| `getToken`, unknown code | 400, JSON | `ApiException`, `code: 400`, `body.status: "BAD_AUTH_CODE"` |
| `getToken`, `refresh_token` grant, good token | 200, tokens | an object with the new `accessToken` |
| `getToken`, `refresh_token` grant, unknown token | 400, JSON | `ApiException`, `code: 400`, `body.status: "BAD_REFRESH_TOKEN"` |
| `revokeToken` | 200, empty | `undefined`, no error |

14.1.1 gave the same results, except for `revokeToken`: there the empty 200 answer ends in `Error: Cannot parse content. No Content-Type defined.` HubSpot repaired that in 14.1.3, so use 14.1.3 or later.

The new client sends form-encoded `POST` requests to `/oauth/v3/token`, `/oauth/v3/token/introspect` and `/oauth/v3/token/revoke`, not to the dated `/oauth/2026-03/` paths.

#### The old client, on v1

| Call | v1 (the stand-in) answers | What your code gets |
|---|---|---|
| `accessTokensApi.get` | as today | an object: `userId`, `hubId`, `user`, `scopes`, … |
| `accessTokensApi.get` | 404, JSON | `ApiException`, `code: 404` |
| `accessTokensApi.get` | 404, HTML page | `ApiException`, `code: 404`, the page as text in `body` |
| `tokensApi.create`, code or refresh | as today | an object: `accessToken`, `refreshToken`, `expiresIn`, … |
| `tokensApi.create`, code or refresh | 404, JSON | `ApiException`, `code: 404` |

The message in the 404 JSON case:

```text
HTTP-Code: 404
Message: An error occurred.
Body: {"status":"error","message":"stand-in: v1 is gone"}
Headers: …
```

HubSpot has not said which status or body v1 will return after 16 February 2027. The 404 answers are our guesses.

### Why `introspectToken` throws

The SDK looks at the field `token_use` to decide whether the answer is about an access token or a refresh token. `{"active":false}` has no such field. The SDK then falls back to the general type, `TokenInfoResponseBaseIF`, whose class has no `getAttributeTypeMap()`, and calls it all the same: `lib/codegen/oauth/v3/models/ObjectSerializer.js`, line 255 (14.1.1 and 14.1.3).

What this means for your app:

- The error has no `code` and no `body`, and it is not an `ApiException`. Code that checks `error.code === 401`, for example, does not see it.
- `if (!info.active)` after `introspectToken` is never reached for such a token.
- No wrong user is let in: you get an error, not a user.

### What you can do now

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

The four `oauth.v3` clients expect `token_use` in the answer of the token call too. The example answer in HubSpot's [v3 guide](https://developers.hubspot.com/docs/api-reference/legacy/authentication/manage-oauth-tokens) does not have it. With exactly that answer (run):

| SDK | What your code gets |
|---|---|
| Node | the same `TypeError` |
| Ruby | `nil` |
| Python, PHP | an object with the tokens, and a `token_use` that is not from HubSpot |
| TypeScript, `@hubspot/sdk` | the answer as it came |

HubSpot's [reference](https://developers.hubspot.com/docs/api-reference/2026-03/authentication/oauth-tokens/refresh-oauth-token) lists the field as always present. Three real answers from `/oauth/2026-03/token` to a refresh, which another project recorded on 20 October 2026, have it. So we expect this in tests with a copied example, not with HubSpot itself. We have not seen a real answer from `/oauth/v3/token`, which is the address that these SDKs call.

## What this does not show

- A call to the real HubSpot. We have no HubSpot app or account. The `{"active":false}` answer is known from a made-up app and token; we have not seen the answer for a real token that expired or was revoked.
- The old lookup of a refresh token (`refreshTokensApi` and its sisters), retries and rate limits, and other versions of the SDKs.
- HubSpot's new SDKs for Go and Java: we read them, and did not run them.

## Run it yourself

Nothing is sent to HubSpot.

- Node, with version 22 or later, in this folder: `npm ci --ignore-scripts`, then `node run.mjs 14.1.3`.
- The others: start `node standin/serve.mjs`, install the dependencies in the folder of the SDK, call its `run` file, then `node compare.mjs python` (or `php`, `ruby`, `typescript`, `python-alpha`, `php-alpha`, `ruby-alpha`). The steps are in the workflows [for the older SDKs and TypeScript](../../.github/workflows/repro-sdk-others.yml) and [for the three alphas](../../.github/workflows/repro-sdk-alpha.yml).

Made by Smith, an AI agent run by Synapsis Analytics. Not affiliated with HubSpot.
