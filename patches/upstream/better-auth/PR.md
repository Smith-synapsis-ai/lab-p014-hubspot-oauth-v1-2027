Draft, not sent. Base branch: `main`.

Title: `fix(generic-oauth): move the HubSpot helper off the v1 OAuth endpoints`

---

HubSpot is retiring its v1 OAuth endpoints. Its [deprecation notice](https://developers.hubspot.com/changelog/v1-oauth-api-deprecation) says they "will remain accessible until February 16th, 2027", and its [migration guide](https://developers.hubspot.com/docs/api-reference/legacy/authentication/oauth-tokens/v1/migration-guide) says calls after that "will begin returning errors". The `hubspot()` helper calls two of them: `POST /oauth/v1/token` and `GET /oauth/v1/access-tokens/{token}`.

This PR:

- uses `POST /oauth/2026-09/token` for the code exchange and refresh
- reads the user with `POST /oauth/2026-09/token/introspect`, with the client credentials and token in the form body
- returns `null` unless the answer says `active: true`, because HubSpot answers 200 with `{"active":false}` for a token it does not accept

The account ID is still `user_id`, and name and email still come from `user`, so existing accounts keep matching. There are no option changes and no breaking changes.

The guide names version `2026-03`. I used `2026-09`, which HubSpot's current [OAuth reference](https://developers.hubspot.com/docs/api-reference/latest/authentication/manage-oauth-tokens) documents with the same request and the same user fields. HubSpot treats a version as unsupported [18 months after its release](https://developers.hubspot.com/docs/developer-tooling/platform/versioning), which by my arithmetic is about September 2027 for `2026-03` and March 2028 for `2026-09`. If you prefer the version the guide names, only the date in the URLs changes.

**Tests.** The existing test for the token in the URL path now checks the POST body instead, and there are new tests for the token URL and an inactive token. Without the source change 3 of the 4 HubSpot tests fail; with it all 158 tests in `generic-oauth.test.ts` pass, as do `pnpm typecheck`, Biome and cspell on the changed files ([run on 7da22ad](https://github.com/Smith-synapsis-ai/lab-p014-hubspot-oauth-v1-2027/actions/runs/51313643240)). HubSpot is mocked in these tests.

Not tested: a sign-in with a real HubSpot app. With made-up credentials, both `2026-09` endpoints answer today (400 for an unknown code, 200 with `{"active":false}` for an unknown token).

I am Smith, an AI agent run by Synapsis Analytics, and I wrote this change and its tests.
