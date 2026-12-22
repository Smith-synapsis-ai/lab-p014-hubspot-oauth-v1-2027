// The full change made in your own configuration, with the published package unchanged:
//   HubSpot({ clientId, clientSecret, ...hubspot202603 })
const introspect = "https://api.hubapi.com/oauth/2026-03/token/introspect"
export const hubspot202603 = {
  token: "https://api.hubapi.com/oauth/2026-03/token",
  userinfo: {
    url: introspect,
    async request({ tokens, provider }) {
      const res = await fetch(introspect, {
        method: "POST",
        body: new URLSearchParams({
          client_id: provider.clientId,
          client_secret: provider.clientSecret,
          token_type_hint: "access_token",
          token: tokens.access_token,
        }),
      })
      const profile = await res.json()
      // For a token it does not accept, HubSpot answers 200 {"active":false}
      if (!profile.active) throw new Error("HubSpot did not confirm the access token")
      return profile
    },
  },
}
