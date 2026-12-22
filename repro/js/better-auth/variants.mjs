// The configurations under test. Each is one entry for genericOAuth({ config: [ ... ] }).
import { hubspot } from "better-auth/plugins/generic-oauth"
import { hubspot202603 } from "./patch/hubspot-2026-03.mjs"

export const variants = {
  // The helper as better-auth publishes it. "patched" is the same line: the workflow changes the installed file first.
  published: (options) => hubspot(options),
  patched: (options) => hubspot(options),

  // The tempting half of the fix: only the token URL. The user is still read from the v1 endpoint.
  "token-url-only": (options) => ({
    ...hubspot(options),
    tokenUrl: "https://api.hubapi.com/oauth/2026-03/token",
  }),

  // The full change in your own configuration, with the published package unchanged
  "own-config": (options) => hubspot202603(options),
}
