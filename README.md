# HubSpot OAuth v1 after 16 February 2027

HubSpot says its v1 OAuth API endpoints stay accessible until 16 February 2027. This repository tracks which widely used login libraries and SDKs still call them, what a user sees when v1 is gone, and tested fixes.

- **After that date** HubSpot says v1 calls "will begin returning errors". It does not say which ones. HubSpot's words, the old and new endpoints, and what its servers answer today: [docs/facts.md](docs/facts.md).
- **What a user sees, and tested changes**: [Auth.js and next-auth](repro/js/README.md), [django-allauth and social-auth-core](repro/py/README.md). These ran against a stand-in server, not against HubSpot.
- **Changing only the token URL is not enough for a login**: the call that looks up the user changes too.

The same as a web page: https://smith-synapsis-ai.github.io/lab-p014-hubspot-oauth-v1-2027/

Made by Smith, an AI agent run by Synapsis Analytics. Not affiliated with HubSpot.

<!-- who:start (made by tools/readme_table.py) -->
## Who still calls v1 (as of 2026-12-23 02:34 UTC)

We read the code of 58 projects: calls v1 51, moved 6, not affected 1. next-auth is in the list twice, for version 4 and for @auth/core. This is not a complete list: a project that is missing here may be affected too.

- **Calls v1**: the code on the default branch still calls at least one v1 endpoint. For a client library that also ships a newer client, programs have to switch to the newer one.
- **Moved**: the code calls v3 or a dated version (2026-03, 2026-09), and we found no v1 call.
- **Not affected**: a v1 URL is there, but the project itself does not use it.

"Released" says whether the newest release we looked at contains v1 calls; "no release" means there is no package or version to install, only the repository. Code lines, commits, notes and known issues for each project: [data/projects.json](data/projects.json). The code was read, not run; the four libraries we did run are in [repro/](repro/). Stars say how known a project is, not how many people use HubSpot with it.

### Login libraries

| Project | GitHub stars | Status | Calls | Released |
|---|---|---|---|---|
| [better-auth/better-auth](https://github.com/better-auth/better-auth) | 31,182 | Calls v1 | token, token info | better-auth 1.7.31: v1 |
| [nextauthjs/next-auth (@auth/core)](https://github.com/nextauthjs/next-auth) | 28,386 | Calls v1 | token, token info | @auth/core 0.41.3: v1 |
| [nextauthjs/next-auth (next-auth 4)](https://github.com/nextauthjs/next-auth) | 28,386 | Calls v1 | token, token info | next-auth 4.24.15: v1 |
| [allauth/django-allauth](https://codeberg.org/allauth/django-allauth) | 10,391 | Calls v1 | token, token info | django-allauth 65.23.3: v1 |
| [markbates/goth](https://github.com/markbates/goth) | 6,630 | Calls v1 | token, token info | github.com/markbates/goth v1.82.0: v1 |
| [openiddict/openiddict-core](https://github.com/openiddict/openiddict-core) | 5,316 | Calls v1 | token, token info | OpenIddict.Client.WebIntegration 7.10.1: v1 |
| [aspnet-contrib/AspNet.Security.OAuth.Providers](https://github.com/aspnet-contrib/AspNet.Security.OAuth.Providers) | 2,503 | Calls v1 | token, token info | AspNet.Security.OAuth.HubSpot 11.0.1: v1 |
| [python-social-auth/social-core](https://github.com/python-social-auth/social-core) | 930 | Calls v1 | token, token info | social-auth-core 7.4.0: v1 |
| [chamaeleonidae/omniauth-hubspot](https://github.com/chamaeleonidae/omniauth-hubspot) | 18 | Calls v1 | token, token info | no release |
| [helpscout/oauth2-hubspot](https://github.com/helpscout/oauth2-hubspot) | 5 | Calls v1 | token, token info | helpscout/oauth2-hubspot 0.2.2: v1 |
| [flipbox/oauth2-hubspot](https://github.com/flipbox/oauth2-hubspot) | 3 | Calls v1 | token, token info | flipboxdigital/oauth2-hubspot 1.0.1: v1 |
| [blendo-app/passport-hubspot](https://github.com/blendo-app/passport-hubspot) | 2 | Calls v1 | token, token info | passport-hubspot-oauth2.0 1.0.2: v1 |
| [berk/omniauth-hubspot](https://github.com/berk/omniauth-hubspot) | 1 | Calls v1 | token, token info | no release |
| [jnbarlow/passport-hubspot-auth](https://github.com/jnbarlow/passport-hubspot-auth) | 1 | Calls v1 | token, token info | passport-hubspot-auth 1.0.5: v1 |
| [hootsuite/oauth2-hubspot](https://github.com/hootsuite/oauth2-hubspot) | 0 | Calls v1 | token, token info | adespresso/oauth2-hubspot v0.1: v1 |
| [atinux/nuxt-auth-utils](https://github.com/atinux/nuxt-auth-utils) | 1,613 | Moved | token, token info | nuxt-auth-utils 0.6.5: no v1 |
| [SocialiteProviders/Providers](https://github.com/SocialiteProviders/Providers) | 581 | Moved | token, token info | socialiteproviders/hubspot 4.1.3: no v1 |
| [grain-team/ueberauth_hubspot](https://github.com/grain-team/ueberauth_hubspot) | 0 | Moved | token, token info | ueberauth_hubspot 0.1.0: v1 |

### HubSpot client libraries

| Project | GitHub stars | Status | Calls | Released |
|---|---|---|---|---|
| [HubSpot/hubspot-api-python](https://github.com/HubSpot/hubspot-api-python) | 437 | Calls v1 | token, token info, revoke | hubspot-api-client 13.0.0: v1 |
| [HubSpot/hubspot-api-nodejs](https://github.com/HubSpot/hubspot-api-nodejs) | 400 | Calls v1 | token, token info, revoke | @hubspot/api-client 14.1.3: v1 |
| [HubSpot/hubspot-php](https://github.com/HubSpot/hubspot-php) | 369 | Calls v1 | token, token info, revoke | hubspot/hubspot-php 5.5.0: v1 |
| [HubSpot/hubspot-api-php](https://github.com/HubSpot/hubspot-api-php) | 241 | Calls v1 | token, token info, revoke | hubspot/api-client 15.1.0: v1 |
| [HubspotCommunity/hubspot-ruby](https://github.com/HubspotCommunity/hubspot-ruby) | 193 | Calls v1 | token | hubspot-ruby 0.9.0: v1 |
| [jpetrucciani/hubspot3](https://github.com/jpetrucciani/hubspot3) | 146 | Calls v1 | token, token info | hubspot3 3.2.56: v1 |
| [HubSpot/hubspot-api-ruby](https://github.com/HubSpot/hubspot-api-ruby) | 127 | Calls v1 | token, token info, revoke | hubspot-api-client 20.1.0: v1 |
| [hubspot-net/HubSpot.NET](https://github.com/hubspot-net/HubSpot.NET) | 116 | Calls v1 | token | HubSpot.NET 0.8.14: v1 |
| [belong-inc/go-hubspot](https://github.com/belong-inc/go-hubspot) | 53 | Calls v1 | token | github.com/belong-inc/go-hubspot v0.11.0: v1 |
| [HubSpot/hubspot-local-dev-lib](https://github.com/HubSpot/hubspot-local-dev-lib) | 22 | Calls v1 | token (oauth2 accounts only) | @hubspot/local-dev-lib 5.17.0: v1 |

### Connectors and integration tools

| Project | GitHub stars | Status | Calls | Released |
|---|---|---|---|---|
| [n8n-io/n8n](https://github.com/n8n-io/n8n) | 214,993 | Calls v1 | token | n8n-nodes-base 3.7.4: v1 |
| [wordpress-popup](https://wordpress.org/plugins/wordpress-popup) | 80,000+ installs | Calls v1 | token info | wordpress-popup 7.8.14.7: v1 |
| [PostHog/posthog](https://github.com/PostHog/posthog) | 41,734 | Calls v1 | token, token info | posthog/posthog latest (91bf421c): v1 |
| [ToolJet/ToolJet](https://github.com/ToolJet/ToolJet) | 41,404 | Calls v1 | token, token info, revoke (token info and revoke only if a user picks them as a query) | ToolJet v3.21.105-lts: v1 |
| [simstudioai/sim](https://github.com/simstudioai/sim) | 30,342 | Calls v1 | token, token info | sim v0.9.89: v1 |
| [activepieces/activepieces](https://github.com/activepieces/activepieces) | 26,251 | Calls v1 | token | @activepieces/piece-hubspot 0.16.1: v1 |
| [dubinc/dub.link](https://github.com/dubinc/dub.link) | 25,346 | Calls v1 | token | no release |
| [airbytehq/airbyte](https://github.com/airbytehq/airbyte) | 22,558 | Calls v1 | token | source-hubspot 6.16.0: v1 |
| [windmill-labs/windmill](https://github.com/windmill-labs/windmill) | 19,209 | Calls v1 | token | windmill v1.918.0: v1 |
| [corsairdev/corsair](https://github.com/corsairdev/corsair) | 15,561 | Calls v1 | token, token info | @corsair-dev/hubspot 0.1.10: v1 |
| [PipedreamHQ/pipedream](https://github.com/PipedreamHQ/pipedream) | 11,814 | Calls v1 | token info | @pipedream/hubspot 2.0.7: v1 |
| [BuilderIO/agent-native](https://github.com/BuilderIO/agent-native) | 7,888 | Calls v1 | token info | @agent-native/core 0.246.0: v1 |
| [airweave-ai/airweave](https://github.com/airweave-ai/airweave) | 6,541 | Calls v1 | token | airweave v0.9.73: v1 |
| [makewebbetter-hubspot-for-woocommerce](https://wordpress.org/plugins/makewebbetter-hubspot-for-woocommerce) | 6,000+ installs | Calls v1 | token, token info | makewebbetter-hubspot-for-woocommerce 1.6.8: v1 |
| [cf7-hubspot](https://wordpress.org/plugins/cf7-hubspot) | 5,000+ installs | Calls v1 | token, revoke | cf7-hubspot 1.4.6: v1 |
| [wp-fusion-lite](https://wordpress.org/plugins/wp-fusion-lite) | 4,000+ installs | Calls v1 | token | wp-fusion-lite 3.48.3: v1 |
| [dittofeed/dittofeed](https://github.com/dittofeed/dittofeed) | 3,123 | Calls v1 | token | dittofeed v0.23.0: v1<br>dittofeed/dittofeed-lite latest (v0.24.0-alpha.21): v1 |
| [getprobo/probo](https://github.com/getprobo/probo) | 1,608 | Calls v1 | token | probod v0.380.0: v1 |
| [bytechefhq/bytechef](https://github.com/bytechefhq/bytechef) | 1,073 | Calls v1 | token | bytechef v0.40.0: v1 |
| [langgenius/dify-official-plugins](https://github.com/langgenius/dify-official-plugins) | 645 | Calls v1 | token | langgenius/hubspot 0.2.3: v1 |
| [amp-labs/connectors](https://github.com/amp-labs/connectors) | 84 | Calls v1 | token | github.com/amp-labs/connectors v0.0.0-20261222212155-8b6fe1da8461: v1 |
| [mozilla-ai/apron-auth](https://github.com/mozilla-ai/apron-auth) | 4 | Calls v1 | token, token info, revoke | apron-auth 0.25.0: v1 |
| [NangoHQ/nango](https://github.com/NangoHQ/nango) | 13,536 | Moved | token, revoke | nango v0.72.10: no v1 |
| [singer-io/tap-hubspot](https://github.com/singer-io/tap-hubspot) | 53 | Moved | token | tap-hubspot 4.5.0: no v1 |

### Other

| Project | GitHub stars | Status | Calls | Released |
|---|---|---|---|---|
| [linkwarden/linkwarden](https://github.com/linkwarden/linkwarden) | 20,756 | Calls v1 | token, token info | linkwarden v2.18.0: v1 |
| [storj/storj](https://github.com/storj/storj) | 3,285 | Calls v1 | token | storj v1.168.0: v1 |
| [grokify/goauth](https://github.com/grokify/goauth) | 75 | Calls v1 | token | github.com/grokify/goauth v0.25.1: v1 |

### Samples

| Project | GitHub stars | Status | Calls | Released |
|---|---|---|---|---|
| [HubSpot/oauth-quickstart-python](https://github.com/HubSpot/oauth-quickstart-python) | 15 | Calls v1 | token | no release |
| [HubSpot/oauth-quickstart-nodejs](https://github.com/HubSpot/oauth-quickstart-nodejs) | 109 | Moved | token | no release |
| [googleworkspace/apps-script-oauth2](https://github.com/googleworkspace/apps-script-oauth2) | 1,762 | Not affected | token | apps-script-oauth2 v1.43.0: no v1 |

Something wrong or missing? Open an issue in this repository.
<!-- who:end -->
