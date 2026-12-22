// Usage: node run.mjs <auth-core|next-auth> <published|token-url-only|options-override|patched> <mode of the stand-in>
//
// One full HubSpot sign-in through the library's own public handler, without a browser: csrf, sign-in, the redirect to
// HubSpot (read, not followed), the callback with a code, the page the user lands on, the session. Then it compares the
// result with expect.json and exits 1 on any difference.
// Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
import { readFileSync, appendFileSync } from "node:fs"
import { createServer } from "node:http"
import { createRequire } from "node:module"
import { stripVTControlCharacters, isDeepStrictEqual, format } from "node:util"
import { hubspot202603 } from "./variants/options-override.mjs"
import { tokenUrlOnly } from "./variants/token-url-only.mjs"

const [library, variant, mode] = process.argv.slice(2)
const extra = { published: {}, patched: {}, "token-url-only": tokenUrlOnly, "options-override": hubspot202603 }[variant]
if (!extra) throw new Error(`unknown variant ${variant}`)

const origin = "http://localhost:3000"
const secret = "lab-secret-not-a-real-one-0123456789"
const options = { clientId: "lab-client-id", clientSecret: "lab-client-secret", ...extra }

// What the library prints, kept as is
const printed = []
for (const level of ["error", "warn", "log"]) {
  const original = console[level]
  console[level] = (...args) => {
    printed.push({ level, text: stripVTControlCharacters(format(...args)) })
    original(...args)
  }
}
const say = (...args) => process.stdout.write(format(...args) + "\n")

let account = null
const events = { signIn: (message) => { account = message.account } }

const libraries = {
  async "auth-core"() {
    const { Auth } = await import("@auth/core")
    const { default: HubSpot } = await import("@auth/core/providers/hubspot")
    const config = () => ({ providers: [HubSpot(options)], secret, trustHost: true, basePath: "/auth", events })
    return { base: "/auth", call: (path, init) => Auth(new Request(origin + path, init), config()) }
  },
  async "next-auth"() {
    // next-auth 4 as a Next.js API route (pages/api/auth/[...nextauth].js); this server does what Next.js does around it
    process.env.NEXTAUTH_URL = origin
    const require = createRequire(import.meta.url)
    const NextAuth = require("next-auth/next").default
    const HubSpot = require("next-auth/providers/hubspot").default
    const base = "/api/auth"
    const server = createServer(async (req, res) => {
      const url = new URL(req.url, origin)
      const chunks = []
      for await (const chunk of req) chunks.push(chunk)
      req.query = { ...Object.fromEntries(url.searchParams), nextauth: url.pathname.slice(base.length + 1).split("/") }
      req.body = Object.fromEntries(new URLSearchParams(Buffer.concat(chunks).toString()))
      req.cookies = Object.fromEntries((req.headers.cookie ?? "").split("; ").filter(Boolean).map((c) => {
        const at = c.indexOf("=")
        return [c.slice(0, at), decodeURIComponent(c.slice(at + 1))]
      }))
      res.status = (code) => { res.statusCode = code; return res }
      res.send = (body) => res.end(typeof body === "object" ? JSON.stringify(body) : body)
      res.json = res.send
      await NextAuth(req, res, { providers: [HubSpot(options)], secret, events })
    })
    await new Promise((resolve) => server.listen(3000, "127.0.0.1", resolve))
    return { base, call: (path, init) => fetch(origin + path, init), close: () => server.close() }
  },
}

const { base, call, close } = await libraries[library]()

// A very small browser: keeps cookies, does not follow redirects by itself
const jar = new Map()
async function visit(path, form) {
  const headers = { cookie: [...jar].map(([k, v]) => `${k}=${v}`).join("; ") }
  const init = { headers, redirect: "manual" }
  if (form) Object.assign(init, { method: "POST", body: new URLSearchParams(form) })
  const res = await call(path, init)
  for (const line of res.headers.getSetCookie()) {
    const pair = line.split(";")[0]
    const at = pair.indexOf("=")
    if (pair.slice(at + 1) === "") jar.delete(pair.slice(0, at))
    else jar.set(pair.slice(0, at), pair.slice(at + 1))
  }
  return res
}
const local = (location) => location.startsWith(origin) ? location.slice(origin.length) : location

const { csrfToken } = await (await visit(`${base}/csrf`)).json()
const toHubSpot = (await visit(`${base}/signin/hubspot`, { csrfToken, callbackUrl: `${origin}/welcome` })).headers.get("location")
say("\nSign-in sends the user to:", toHubSpot)
const authorize = new URL(toHubSpot)
if (authorize.origin + authorize.pathname !== "https://app.hubspot.com/oauth/authorize") throw new Error("not HubSpot's page")

const back = new URLSearchParams({ code: "lab-code" })
if (authorize.searchParams.has("state")) back.set("state", authorize.searchParams.get("state"))
say("\n--- What the library prints during the callback ---")
printed.length = 0
const callback = await visit(`${base}/callback/hubspot?${back}`)
const duringCallback = printed.splice(0)
say("--- end ---\n")

// The page the user ends on: follow redirects inside the library, stop at the application's own page
const steps = [local(callback.headers.get("location") ?? "")]
let page = null
while (steps.at(-1).startsWith(base) && steps.length < 5) {
  const res = await visit(steps.at(-1))
  const next = res.headers.get("location")
  if (next) { steps.push(local(next)); continue }
  const text = (await res.text()).replace(/<(style|script)[\s\S]*?<\/\1>/g, " ").replace(/<[^>]+>/g, " ")
    .replace(/&quot;/g, '"').replace(/&#x27;|&#39;/g, "'").replace(/\s+/g, " ").trim()
  page = { status: res.status, text }
  break
}
const session = await (await visit(`${base}/session`)).json()
close?.()

const result = {
  signedIn: Boolean(session?.user),
  redirects: steps,
  page,
  user: session?.user ?? null,
  // auth-core makes up a random id when the profile has none
  accountId: account && (/^[0-9a-f]{8}-/.test(account.providerAccountId) ? "random UUID" : account.providerAccountId),
}
const requests = readFileSync(process.env.REQUEST_LOG, "utf8").trim().split("\n").filter(Boolean).map((l) => JSON.parse(l))
result.requests = requests.map((r) => `${r.method} ${r.path} ${r.status}`)
const errors = duringCallback.filter((p) => p.level === "error").map((p) => p.text)

say("RESULT", JSON.stringify(result, null, 2))
say("RECORD", JSON.stringify({ key: `${library} ${variant} ${mode}`, result, errors }))
if (process.env.GITHUB_STEP_SUMMARY) {
  appendFileSync(process.env.GITHUB_STEP_SUMMARY, `### ${library}, ${variant}, stand-in: ${mode}\n\n` +
    "```json\n" + JSON.stringify(result, null, 2) + "\n```\n\n```text\n" + (errors.join("\n") || "(no error printed)") + "\n```\n")
}

const { errorLines, ...want } = JSON.parse(readFileSync(new URL("./expect.json", import.meta.url)))[`${library} ${variant} ${mode}`] ?? {}
let ok = isDeepStrictEqual(result, want)
if (!ok) say("DIFFERENT from expect.json, which says", JSON.stringify(want, null, 2))
const all = errors.join("\n")
if ((errorLines?.length ?? 0) === 0 ? errors.length > 0 : !errorLines.every((line) => all.includes(line))) {
  ok = false
  say("Printed errors are DIFFERENT from expect.json, which says", errorLines)
}
say(ok ? "As expected." : "NOT as expected.")
process.exit(ok ? 0 : 1)
