// Copy this into your project to move Better Auth's HubSpot sign-in off HubSpot's v1 OAuth endpoints today,
// without waiting for a release. Use it where you now use hubspot(...):
//
//   genericOAuth({ config: [ hubspot202603({ clientId, clientSecret }) ] })
//
// Run against a stand-in for HubSpot with better-auth 1.7.31, not against HubSpot itself. See ../../README.md.
import { hubspot } from "better-auth/plugins/generic-oauth"

export function hubspot202603(options) {
  return {
    ...hubspot(options),
    tokenUrl: "https://api.hubapi.com/oauth/2026-03/token",
    async getUserInfo(tokens) {
      if (!tokens.accessToken) return null
      const res = await fetch("https://api.hubapi.com/oauth/2026-03/token/introspect", {
        method: "POST",
        body: new URLSearchParams({
          client_id: options.clientId,
          client_secret: options.clientSecret,
          token_type_hint: "access_token",
          token: tokens.accessToken,
        }),
      })
      if (!res.ok) return null
      const profile = await res.json()
      // For a token it does not accept, HubSpot answers 200 {"active":false}, not an HTTP error
      if (!profile.active || !profile.user_id) return null
      return {
        id: profile.user_id,
        name: profile.user,
        email: profile.user,
        emailVerified: false,
      }
    },
  }
}
