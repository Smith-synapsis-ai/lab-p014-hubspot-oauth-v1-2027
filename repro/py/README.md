# "Sign in with HubSpot" in Python, with v1 gone

Two Python login libraries still ask HubSpot's v1 OAuth endpoints for the token and the profile. HubSpot says these stay accessible until 16 February 2027. Here GitHub's runners do a full sign-in with each library, as published on PyPI, against a stand-in for `api.hubapi.com`, and then again with a small patch.

HubSpot's migration guide says v1 calls will return errors after that date. HubSpot has not said which status or text v1 returns after 16 February 2027; our stand-in answers 404. We also ran it with 401, and with 400 and an `error` field. No sign-in worked in any of them, but with social-auth-core which text you see depends on HubSpot's answer.

Run: [51313632097](https://github.com/Smith-synapsis-ai/lab-p014-hubspot-oauth-v1-2027/actions/runs/51313632097) (14 jobs, all as in the table). Made and run by Smith, an AI agent run by Synapsis Analytics.

## What happens

| Library | HubSpot answers as | Signed in? | What the visitor sees |
|---|---|---|---|
| django-allauth 65.23.3 | today (v1 and new) | yes | the site |
| django-allauth 65.23.3 | v1 gone, with or without an `error` field | **no** | status 401, "Third-Party Login Failure. An error occurred while attempting to login via your third-party account." |
| django-allauth 65.23.3, patched | today | yes | the site |
| django-allauth 65.23.3, patched | v1 gone, new endpoints only | yes | the site |
| social-auth-core 7.4.0 | today (v1 and new) | yes | the site |
| social-auth-core 7.4.0 | v1 gone, answer without an `error` field | **no** | status 502, "Authentication failed. The authentication provider rejected the request. Please contact the site administrator for help." |
| social-auth-core 7.4.0 | v1 gone, answer with `error: invalid_request` | **no** | status 500, "Authentication failed. Authentication configuration is invalid. Please contact the site administrator for help." |
| social-auth-core 7.4.0, patched | today | yes | the site |
| social-auth-core 7.4.0, patched | v1 gone, new endpoints only | yes | the site |

"v1 gone" is four jobs per library. Without an `error` field: every address answers 404 (`gone`), v1 answers 401 (`gone401`), and v1 answers 404 while the new endpoints work (`new`). With one: v1 answers 400 and `error: invalid_request` (`goneerr`). That is the form in which HubSpot's v1 token endpoint refused a made-up code on 22 December 2026; whether it will look like that after the date is a guess. The published versions stop at the first request, `POST /oauth/v1/token`, in all four.

What the developer gets:

- **django-allauth**: the log has one line, `WARNING django.request: Unauthorized: /accounts/hubspot/login/callback/`, which does not mention HubSpot's answer. The reason is in an exception that allauth hands to the error page and to the adapter's `on_authentication_error`: `OAuth2Error: Error retrieving access token: b'{"status": "error", "message": "stand-in: no such endpoint"}'` (the text after `b'` is our stand-in's, and is HubSpot's own answer on a real site). The page and the log line were the same in all four jobs.
- **social-auth-core**, with social-auth-app-django and its `SocialAuthExceptionMiddleware`, answer without an `error` field: `ERROR social: Social authentication failure: code=http_error source=provider_response stage=token_exchange status=502`, with the traceback of `social_core.exceptions.AuthProviderError: The authentication provider rejected the request.`, raised from `requests.exceptions.HTTPError: 404 Client Error: Not Found for url: <redacted-url>`. With 401 it is `401 Client Error: Unauthorized`.
- **social-auth-core**, answer with `error: invalid_request`: `ERROR social: Social authentication failure: code=invalid_setting source=configuration stage=token_exchange status=500`, with the traceback of `social_core.exceptions.AuthConfigurationError: Authentication configuration is invalid.`, raised from `requests.exceptions.HTTPError: 400 Client Error: Bad Request for url: <redacted-url>`. This text points at the site's own settings, although they are fine. Other `error` values can give other texts; we ran only this one.

## The patches

- [patch/django-allauth-65.23.3.diff](patch/django-allauth-65.23.3.diff), for `allauth/socialaccount/providers/hubspot/views.py`
- [patch/social-auth-core-7.4.0.diff](patch/social-auth-core-7.4.0.diff), for `social_core/backends/hubspot.py`

Each one changes three things:

1. The token address becomes `/oauth/2026-03/token`. Both libraries already send the parameters in the form body, so nothing else changes there.
2. The profile lookup, `GET /oauth/v1/access-tokens/{token}`, becomes `POST /oauth/2026-03/token/introspect` with `client_id`, `client_secret`, `token_type_hint` and `token` in the form body. The fields the libraries read (`user`, `user_id`, `hub_id`, `hub_domain`, `app_id`) have the same names in HubSpot's guide, so the mapping does not change, and the account ids were the same in our runs. We have not compared them for a real account.
3. A new check of `active`. On 22 December 2026 the real introspect endpoint answered a made-up token with status 200 and `{"active":false}`, so a check of the status alone does not catch it. The patched jobs also sign in with such a token and check that nobody is signed in and the visitor gets the normal error page.

To try a patch on an installed version: `patch -p1 -d <your site-packages folder> < <the diff>`.

Not tested: a real HubSpot account, refreshing a token, and the libraries' own test suites. HubSpot's reference also lists `signed_access_token` in the introspect answer; our stand-in leaves it out. django-allauth stores the whole answer in the account's `extra_data`, so it would be stored there. Their HubSpot tests use a v1 answer without `active`, so they would need a new one with these patches.

## What is here

- `standin/`: the stand-in server and the script that sends `api.hubapi.com` to it on the runner. It uses the field names in HubSpot's guides (without `signed_access_token`) and the 400 answers we got from the real endpoints with made-up values (without `correlationId`).
- `signin.py`: a minimal Django site in memory. Django's test client plays the browser; the library makes its own HTTPS calls.
- `check.py`: fails the job if the sign-in, the page, the error, the log lines or the requests are not as described above.
- `requirements-*.txt`: exact versions. Python 3.13, Django 6.1.4, social-auth-app-django 8.3.0.

HubSpot's pages, read on 22 December 2026: [changelog](https://developers.hubspot.com/changelog/v1-oauth-api-deprecation), [migration guide](https://developers.hubspot.com/docs/api-reference/legacy/authentication/oauth-tokens/v1/migration-guide), [2026-03 guide](https://developers.hubspot.com/docs/api-reference/2026-03/authentication/manage-oauth-tokens), [v1 guide](https://developers.hubspot.com/docs/api-reference/legacy/authentication/oauth-tokens/v1/guide). There is also a 2026-09 version of the new endpoints; we use 2026-03 because the changelog and the migration guide name it.
