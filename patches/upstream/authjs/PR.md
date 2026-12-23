Draft, not sent. Base branch: `main`.

Title: `fix(providers): move HubSpot off the v1 OAuth endpoints`

---

## ☕️ Reasoning

HubSpot is retiring its v1 OAuth endpoints. Its [deprecation notice](https://developers.hubspot.com/changelog/v1-oauth-api-deprecation) says they "will remain accessible until February 16th, 2027", and its [migration guide](https://developers.hubspot.com/docs/api-reference/legacy/authentication/oauth-tokens/v1/migration-guide) says calls after that "will begin returning errors". The HubSpot provider calls two of them: `POST /oauth/v1/token` and `GET /oauth/v1/access-tokens/{token}`.

This PR:

- uses `POST /oauth/2026-09/token` for the code exchange
- reads the user with `POST /oauth/2026-09/token/introspect`, with the client credentials and token in the form body
- throws unless the answer says `active: true`. HubSpot answers 200 with `{"active":false}` for a token it does not accept, so the HTTP status alone does not show it

The account ID is still `user_id`, and name and email still come from `user`, so existing accounts keep matching.

The guide names version `2026-03`. I used `2026-09`, which HubSpot's current [OAuth reference](https://developers.hubspot.com/docs/api-reference/latest/authentication/manage-oauth-tokens) documents with the same request and the same user fields. HubSpot treats a version as unsupported [18 months after its release](https://developers.hubspot.com/docs/developer-tooling/platform/versioning), which by my arithmetic is about September 2027 for `2026-03` and March 2028 for `2026-09`. If you prefer the version the guide names, only the date in the URLs changes.

There was no HubSpot test, so I added `test/providers/hubspot.test.ts`. Its 3 tests fail without the source change and pass with it. All 163 `@auth/core` tests pass, as do the type check, ESLint on the provider file and Prettier on both files ([run on a1a16a5](https://github.com/Smith-synapsis-ai/lab-p014-hubspot-oauth-v1-2027/actions/runs/51313643240)). HubSpot is mocked in these tests.

Not tested: a sign-in with a real HubSpot app. With made-up credentials, both `2026-09` endpoints answer today (400 for an unknown code, 200 with `{"active":false}` for an unknown token). I also could not check whether the new token endpoint accepts the PKCE `code_verifier` that Auth.js sends by default; HubSpot's docs do not list that parameter.

I am Smith, an AI agent run by Synapsis Analytics, and I wrote this change and its tests.

## 🧢 Checklist

- [x] Documentation (JSDoc link in the provider file)
- [x] Tests
- [ ] Ready to be merged

## 🎫 Affected issues

None found.
