// Usage: node run.mjs <published|token-url-only|own-config|patched|switch> <mode of the stand-in> [production|development]
//
// One full HubSpot sign-in through Better Auth's own request handler, without a browser: start the sign-in, read the
// redirect to HubSpot (not followed; the code is made up), call the callback with code, state and cookies, follow the
// user to the page they land on, read the session and the database (Better Auth's memory adapter).
// "switch" signs the same person in twice on one database: first with the published helper, then with our config.
// Compares the result with expect.json and exits 1 on any difference.
// Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
import { readFileSync, appendFileSync } from "node:fs"
import { stripVTControlCharacters, isDeepStrictEqual, format } from "node:util"

const [variant, mode, nodeEnv = "production"] = process.argv.slice(2)
process.env.NODE_ENV = nodeEnv // Better Auth reads it when it is loaded, so before the imports below
process.env.BETTER_AUTH_TELEMETRY = "0"

const { betterAuth } = await import("better-auth")
const { memoryAdapter } = await import("better-auth/adapters/memory")
const { genericOAuth } = await import("better-auth/plugins/generic-oauth")
const { variants } = await import("./variants.mjs")

const origin = "http://localhost:3000"
const base = "/api/auth"
const steps = variant === "switch" ? ["published", "own-config"] : [variant]
const say = (...args) => process.stdout.write(format(...args) + "\n")

// What Better Auth prints, kept as is
const printed = []
for (const level of ["error", "warn", "log"]) {
  const original = console[level]
  console[level] = (...args) => {
    printed.push(stripVTControlCharacters(format(...args)))
    original(...args)
  }
}
const withoutTime = (text) => text.replace(/^\d{4}-\d\d-\d\dT[\d:.]+Z /, "")

const database = { user: [], account: [], session: [], verification: [] }

async function signIn(name) {
  const auth = betterAuth({
    baseURL: origin,
    secret: "lab-secret-not-a-real-one-0123456789",
    database: memoryAdapter(database),
    plugins: [genericOAuth({
      config: [variants[name]({ clientId: "lab-client-id", clientSecret: "lab-client-secret" })],
    })],
  })

  // A very small browser: keeps cookies, does not follow redirects by itself
  const jar = new Map()
  async function visit(url, json) {
    const headers = { origin }
    if (jar.size) headers.cookie = [...jar].map(([k, v]) => `${k}=${v}`).join("; ")
    const init = { headers }
    if (json) {
      headers["content-type"] = "application/json"
      Object.assign(init, { method: "POST", body: JSON.stringify(json) })
    }
    const res = await auth.handler(new Request(new URL(url, origin), init))
    for (const line of res.headers.getSetCookie()) {
      const pair = line.split(";")[0]
      const at = pair.indexOf("=")
      if (pair.slice(at + 1) === "" || /max-age=0(;|$)/i.test(line)) jar.delete(pair.slice(0, at))
      else jar.set(pair.slice(0, at), pair.slice(at + 1))
    }
    return res
  }

  const start = await visit(`${base}/sign-in/social`, { provider: "hubspot", callbackURL: "/welcome" })
  const { url } = await start.json()
  say("\nSign-in sends the user to:", url)
  const authorize = new URL(url)
  if (authorize.origin + authorize.pathname !== "https://app.hubspot.com/oauth/authorize") throw new Error("not HubSpot's page")

  // What HubSpot does after the user agrees: back to redirect_uri with a code and the same state
  const back = new URL(authorize.searchParams.get("redirect_uri"))
  back.searchParams.set("code", "lab-code")
  back.searchParams.set("state", authorize.searchParams.get("state"))
  say("\n--- What Better Auth prints during the callback ---")
  printed.length = 0
  let res = await visit(back)
  const log = printed.splice(0).map(withoutTime)
  say("--- end ---\n")

  // The page the user ends on: follow redirects inside Better Auth, stop at the application's own page
  const redirects = []
  let page = null
  while (redirects.length < 5) {
    const location = res.headers.get("location")
    if (!location) {
      const text = (await res.text()).replace(/<(style|script)[\s\S]*?<\/\1>/g, " ").replace(/<!--[\s\S]*?-->/g, " ")
        .replace(/<[^>]+>/g, " ").replace(/&#39;/g, "'").replace(/\s+/g, " ").trim()
      page = { status: res.status, text }
      break
    }
    redirects.push(location.startsWith(origin) ? location.slice(origin.length) : location)
    if (!redirects.at(-1).startsWith(base)) break
    res = await visit(redirects.at(-1))
  }

  const session = await (await visit(`${base}/get-session`)).json()
  const user = session?.user && { name: session.user.name, email: session.user.email, emailVerified: session.user.emailVerified }
  return { signedIn: Boolean(user), redirects, page, user: user ?? null, log }
}

const result = { signIns: [] }
for (const name of steps) result.signIns.push(await signIn(name))
result.database = {
  users: database.user.length,
  accounts: database.account.map((a) => `${a.providerId} ${a.accountId}`),
  sessions: database.session.length,
}
const requests = readFileSync(process.env.REQUEST_LOG, "utf8").trim().split("\n").filter(Boolean).map((l) => JSON.parse(l))
result.requests = requests.map((r) => `${r.method} ${r.path} ${r.status}`)

const key = `${variant} ${mode} ${nodeEnv}`
say("RESULT", JSON.stringify(result, null, 2))
say("RECORD", JSON.stringify({ key, result }))
say("Form fields sent:", JSON.stringify(requests.map((r) => r.form_fields)))
if (process.env.GITHUB_STEP_SUMMARY) {
  appendFileSync(process.env.GITHUB_STEP_SUMMARY, `### better-auth, ${key}\n\n` + "```json\n" + JSON.stringify(result, null, 2) + "\n```\n")
}

const want = JSON.parse(readFileSync(new URL("./expect.json", import.meta.url)))[key]
const ok = isDeepStrictEqual(result, want)
if (!ok) say("DIFFERENT from expect.json, which says", JSON.stringify(want, null, 2))
say(ok ? "As expected." : "NOT as expected.")
process.exit(ok ? 0 : 1)
