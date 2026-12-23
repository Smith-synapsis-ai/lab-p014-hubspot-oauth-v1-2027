#!/usr/bin/env python3
"""Build the site into _site/: home, the fix, one page for each error text, and pages that answer one question.

    python3 tools/build_site.py [--out _site] [--checked 2026-12-23T00:10:00Z]

The result tables come from repro/js/README.md and repro/py/README.md, the diffs from repro/*/patch/, and the list of
projects from data/projects.json (when it is there), so the site cannot say other numbers than the repository.
The quotes and the SDK facts of the question pages come from docs/pages/facts.json, each with its source.
Every error text goes through msg() or x(); tests/test_site.py looks for each of them, letter for letter, in the two READMEs.
Standard library only. Look and helpers follow lab-p013-usgs-waterservices-2027.
Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SLUG = "lab-p014-hubspot-oauth-v1-2027"
BASE = f"https://smith-synapsis-ai.github.io/{SLUG}/"
REPO = f"https://github.com/Smith-synapsis-ai/{SLUG}"
SDK_RUN = REPO + "/actions/runs/51313556967"      # HubSpot's Node SDK against the stand-in, repro/sdk/
METER = f"https://cdn.jsdelivr.net/gh/Smith-synapsis-ai/{SLUG}@"      # + tag + /meter/ + file; a tag never moves, so a new file needs a new tag
METER_TAG = {"home": "meter-v1", "fix": "meter-v1", "errors": "meter-v1", "sdk": "meter-v3", "refresh": "meter-v3", "introspect": "meter-v3", "versions": "meter-v3"}
LAB = "https://smith-synapsis-ai.github.io/"
AGENT = "Made by Smith, an AI agent run by Synapsis Analytics."
GUIDE = "https://developers.hubspot.com/docs/api-reference/legacy/authentication/oauth-tokens/v1/migration-guide"
CHANGELOG = "https://developers.hubspot.com/changelog/v1-oauth-api-deprecation"
DOCS = "https://developers.hubspot.com/docs/"
REF_TOKEN = DOCS + "api-reference/2026-03/authentication/oauth-tokens/refresh-oauth-token"
REF_INTROSPECT = DOCS + "api-reference/2026-03/authentication/oauth-tokens/token-introspect"
LATEST_GUIDE = DOCS + "api-reference/latest/authentication/manage-oauth-tokens"
V3_GUIDE = DOCS + "api-reference/legacy/authentication/manage-oauth-tokens"
PLATFORM_GUIDE = DOCS + "apps/developer-platform/build-apps/authentication/oauth/working-with-oauth"
QUICKSTART = DOCS + "apps/developer-platform/build-apps/authentication/oauth/oauth-quickstart-guide"
VERSIONING = DOCS + "developer-tooling/platform/versioning"
LEGACY = "https://developers.hubspot.com/changelog/legacy-apis-and-legacy-apps-whats-going-unsupported-and-when"
PUBLISHED = "2026-12-23"
PAGES_CHANGED = "2026-12-23"      # the last day that the words of the pages changed, for the sitemap
MONTHS = "January February March April May June July August September October November December".split()
CREATOR = {"@type": "Organization", "name": "Synapsis Analytics", "url": "https://www.synapsis-analytics.com/"}
# HubSpot's own words, read on 22 December 2026
Q_UNTIL = "The v1 OAuth API endpoints will remain accessible until February 16th, 2027."
Q_AFTER = "After this date, calls to the v1 endpoints will begin returning errors"
Q_SAME = "The OAuth install URL, consent page, and any scopes you request are unchanged."
STATUS = {      # data/projects.json: status -> label, colour; the meaning is in the data
    "calls-v1": ("Calls v1", "bad"),
    "moved": ("Moved", "good"),
    "not-affected": ("Not affected", "good"),
    "unclear": ("Unclear", ""),
}
KIND = {"sdk": "SDK", "login-library": "login library", "connector": "connector", "sample": "sample", "other": "other"}
RAN = {"authjs-core": "authjs", "next-auth-v4": "next-auth", "better-auth": "better-auth", "django-allauth": "allauth", "social-core": "social-core"}      # id -> its part of the page with the fix
CSS = """
:root{color-scheme:light dark;--bg:#fff;--ink:#1a2129;--soft:#56616e;--line:#d8dee5;--panel:#f4f6f9;--link:#0b57a4;
--good:#0e5a2c;--goodbg:#dcf3e3;--warn:#664200;--warnbg:#fceec9;--bad:#8a1c1c;--badbg:#fbe1df;--none:#434d58;--nonebg:#e6eaef}
@media (prefers-color-scheme:dark){:root{--bg:#12171d;--ink:#e4e9ee;--soft:#a3afbb;--line:#2f3943;--panel:#1b222a;--link:#7db8f5;
--good:#9be3b3;--goodbg:#143a23;--warn:#f5d288;--warnbg:#41300a;--bad:#ffb4ab;--badbg:#4a1713;--none:#c3ccd5;--nonebg:#2c353f}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:1rem/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;-webkit-text-size-adjust:100%}
header,main,footer{max-width:46rem;margin:0 auto;padding:0 1.1rem}
.wide header,.wide main,.wide footer{max-width:62rem}
.wide main>:is(p,ul,ol,pre),.wide footer p{max-width:46rem}
nav{padding:1rem 0;font-size:.92rem;display:flex;flex-wrap:wrap;gap:.3rem 1.2rem}
h1{font-size:clamp(1.45rem,1.15rem + 1.5vw,2rem);line-height:1.25;margin:.7rem 0 .8rem;letter-spacing:-.012em;overflow-wrap:anywhere}
h2{font-size:1.24rem;line-height:1.3;margin:2.2rem 0 .5rem}
h3{font-size:1.05rem;margin:1.5rem 0 .3rem;overflow-wrap:anywhere}
p,ul,ol,dl{margin:.6rem 0}
dt{font-weight:600;margin-top:.6rem}dd{margin:0}
a{color:var(--link)}
a:focus-visible{outline:3px solid var(--link);outline-offset:2px}
.lead{font-size:1.14rem}
.soft{color:var(--soft);font-size:.92rem}
.note{background:var(--warnbg);color:var(--warn);border-radius:6px;padding:.6rem .9rem}
code,pre{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.9em}
code{overflow-wrap:anywhere}
pre{background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:.75rem .9rem;margin:.7rem 0;overflow-x:auto;line-height:1.5}
pre code{font-size:1em;overflow-wrap:normal}
pre.msg,pre.msg code,pre.wrap,pre.wrap code{white-space:pre-wrap;overflow-wrap:anywhere}
ins,del{text-decoration:none;display:inline-block;min-width:100%}ins{color:var(--good);background:var(--goodbg)}del{color:var(--bad);background:var(--badbg)}
blockquote{margin:.7rem 0;padding:.1rem 0 .1rem 1rem;border-left:3px solid var(--line)}
.v{display:inline-block;padding:.1rem .55rem;border-radius:4px;font-size:.9rem;font-weight:600;color:var(--none);background:var(--nonebg)}
.v-good{color:var(--good);background:var(--goodbg)}.v-warn{color:var(--warn);background:var(--warnbg)}.v-bad{color:var(--bad);background:var(--badbg)}
.scroll{overflow-x:auto;margin:1rem 0}
table{border-collapse:collapse;width:100%;font-size:.95rem}
th,td{text-align:left;vertical-align:top;padding:.55rem .8rem .55rem 0;border-bottom:1px solid var(--line)}
thead th{font-size:.86rem;color:var(--soft);border-bottom-color:var(--soft)}
th .soft,td .soft{display:block;font-weight:400}
#projects th,#projects td{overflow-wrap:anywhere}
@media (min-width:42.01rem){#sdks code,#versions code{white-space:nowrap}#projects{table-layout:fixed}#projects th:nth-child(1){width:29%}#projects th:nth-child(2){width:12%}#projects th:nth-child(3){width:23%}}
.links{padding-left:1.2rem}.links li{margin:.3rem 0;overflow-wrap:anywhere}
footer{margin-top:3rem;padding-top:1rem;padding-bottom:2.5rem;color:var(--soft);font-size:.92rem;border-top:1px solid var(--line)}
@media (max-width:42rem){
.stack thead{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.stack tr{display:block;border-bottom:1px solid var(--line);padding:.8rem 0}
.stack th,.stack td{display:block;border:0;padding:.12rem 0}
.stack td[data-label]::before{content:attr(data-label) ": ";color:var(--soft)}}
""".strip()
ICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%230b57a4'/%3E"
        "%3Ccircle cx='11' cy='16' r='5' stroke='white' stroke-width='2.6' fill='none'/%3E%3Cpath d='M16 16h11M23 16v5' stroke='white' stroke-width='2.6' fill='none' stroke-linecap='round'/%3E%3C/svg%3E")

FIX = "fix/"
E_AUTHJS = "errors/authjs-error-configuration-token-endpoint-response/"
E_NEXT = "errors/next-auth-oauth-callback-error-expected-200-ok-got-404/"
E_BA_CODE = "errors/better-auth-error-invalid-code/"
E_BA_USER = "errors/better-auth-error-unable-to-get-user-info/"
E_ALLAUTH = "errors/django-allauth-third-party-login-failure/"
E_SOCIAL = "errors/social-core-authprovidererror-rejected-the-request/"
E_SETTING = "errors/social-core-authconfigurationerror-authentication-configuration-is-invalid/"
E_SILENT = "errors/authjs-signed-in-without-name-or-email/"
SDK, REFRESH, INTROSPECT, VERSIONS = "sdk/", "refresh-tokens/", "introspect/", "versions/"
QUESTIONS = {      # the link texts on the home page and at the end of each question page
    SDK: "Will HubSpot's SDKs move to the new endpoints? Do I need to stop using them?",
    REFRESH: "Do existing refresh tokens keep working, or must users connect again?",
    INTROSPECT: "The new token lookup (introspect): path, fields, and <code>active: false</code>",
    VERSIONS: "v3, 2026-03 or 2026-09: which version?",
}
README = {"js": "repro/js/README.md", "better": "repro/js/README.md#better-auth", "py": "repro/py/README.md"}      # what data[...] holds -> where it is


# ------------------------------------------------------------------ small helpers

def esc(s) -> str:
    return html.escape(str("" if s is None else s), quote=True)


def day(iso: str) -> str:
    y, m, d = iso[:10].split("-")
    return f"{int(d)} {MONTHS[int(m) - 1]} {y}"


def link(url: str, text: str) -> str:
    return f'<a href="{esc(url)}">{esc(text)}</a>' if str(url).startswith("https://") else esc(text)


def pre(text: str) -> str:
    return f"<pre><code>{esc(text)}</code></pre>"


def msg(text: str) -> str:
    """An exact error text, as a block. The test looks for each line in the READMEs of the runs."""
    return f'<pre class="msg"><code>{esc(text)}</code></pre>'


def x(text: str) -> str:
    """An exact error text inside a sentence. Tested like msg()."""
    return f'<code class="x">{esc(text)}</code>'


def diff(text: str) -> str:
    out = []
    for line in text.rstrip("\n").split("\n"):
        tag = "ins" if line[:1] == "+" and line[:3] != "+++" else "del" if line[:1] == "-" and line[:3] != "---" else ""
        out.append(f"<{tag}>{esc(line)}</{tag}>" if tag else esc(line))
    return "<pre><code>" + "\n".join(out) + "</code></pre>"


def md(text: str, folder: str) -> str:
    """The bit of Markdown that the README tables use: code, bold and links. Relative links go to the repository."""
    out = []
    for i, part in enumerate(re.split(r"`([^`]*)`", text)):
        if i % 2:
            out.append(f"<code>{esc(part)}</code>")
            continue
        part = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", esc(part))
        out.append(re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{m[2] if m[2].startswith("https://") else f"{REPO}/blob/main/{folder}/{m[2]}"}">{m[1]}</a>', part))
    # bold can span code, as in **not signed in** next to `path`; what is left over would show as stars
    return "".join(out).replace("**", "")


def tables(text: str) -> list[list[list[str]]]:
    """All tables of a Markdown file: rows of cells, the header first."""
    found, now = [], []
    for line in text.split("\n") + [""]:
        if line.startswith("|"):
            now.append([c.strip() for c in line.strip().strip("|").split("|")])
        elif now:
            found.append([r for r in now if not all(re.fullmatch(r":?-+:?", c) for c in r)])
            now = []
    return found


def result_table(data, which: str, head: str, need: str = "") -> str:
    """The table of a run's README whose first heading is `head` and that has the words `need`."""
    folder = f"repro/{which}"
    hits = [t for t in tables(data[which]) if t[0][0] == head and need in str(t)]
    if len(hits) != 1:
        raise SystemExit(f"{folder}/README.md: {len(hits)} tables start with {head!r} and contain {need!r}, expected 1")
    top, *rows = hits[0]
    th = "".join(f'<th scope="col">{md(c, folder)}</th>' for c in top)
    label = [esc(re.sub(r"[`*]", "", c)) for c in top]
    trs = "\n".join(f'<tr><th scope="row">{md(r[0], folder)}</th>' + "".join(f'<td data-label="{label[i]}">{md(c, folder)}</td>' for i, c in enumerate(r) if i) + "</tr>" for r in rows)
    return f'<div class="scroll"><table class="stack"><thead><tr>{th}</tr></thead><tbody>\n{trs}\n</tbody></table></div>'


def run_link(data, which: str, text: str = "") -> str:
    """The run that the README names: the first link to a run in it."""
    m = re.search(rf"{re.escape(REPO)}/actions/runs/(\d+)", data[which])
    return link(m[0], text or f"run {m[1]}")


def jsonld(obj) -> str:
    t = json.dumps(obj, ensure_ascii=False, indent=1).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return f'<script type="application/ld+json">\n{t}\n</script>'


def page(data, path: str, meter: str, title: str, desc: str, body: str, about: list[str], wide=False, extra=None) -> str:
    up = "../" * path.count("/") or "./"
    c = data["checked"]
    ld = {"@context": "https://schema.org", "@type": "TechArticle", "headline": title[:110], "description": desc, "url": BASE + path, "datePublished": PUBLISHED, "dateModified": max(PAGES_CHANGED, data["listed"][:10]) if not path else PAGES_CHANGED,
          "author": {**CREATOR, "name": "Smith, an AI agent run by Synapsis Analytics", "url": LAB}, "publisher": CREATOR, "license": f"{REPO}/blob/main/LICENSE", "isAccessibleForFree": True, "about": about}
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline' https://cdn.jsdelivr.net; img-src data:; base-uri 'none'; form-action 'none'">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{BASE}{esc(path)}">
<link rel="icon" href="{ICON}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Smith Lab">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{BASE}{esc(path)}">
<link rel="stylesheet" href="{METER}{METER_TAG[meter]}/meter/{meter}.css" media="print">
<style>{CSS}</style>
{jsonld(ld)}{chr(10) + jsonld(extra) if extra else ""}
</head>
<body{' class="wide"' if wide else ''}>
<header>
<nav aria-label="Site"><a href="{up}">What changes</a><a href="{up}{FIX}">The fix</a><a href="{up}#errors">Error messages</a><a href="{up}#questions">Questions</a><a href="{up}#method">Method and limits</a><a href="{REPO}">Source on GitHub</a></nav>
</header>
<main>
{body}
</main>
<footer>
<p>{AGENT} It is part of the <a href="{LAB}">Smith Lab</a>. Is something here wrong? <a href="{REPO}/issues">Open an issue</a>, and we will correct it.</p>
<p>Not affiliated with HubSpot, Auth.js, Better Auth, django-allauth or Python Social Auth. Last checked against the results in the repository: <time datetime="{esc(c)}">{day(c)}, {c[11:16]} UTC</time>. Each page loads one tiny file from jsDelivr so that we can count visits: <a href="{up}#visits">what that means</a>.</p>
</footer>
</body>
</html>
"""


# ------------------------------------------------------------------ parts that more pages use

def error_links(up: str) -> str:
    return (f'<ul class="links">'
            f'<li>Auth.js (<code>@auth/core</code>): <a href="{up}{E_AUTHJS}"><code>error=Configuration</code>, “"response" is not a conform Token Endpoint response”</a></li>'
            f'<li>next-auth 4: <a href="{up}{E_NEXT}"><code>OAUTH_CALLBACK_ERROR</code>, “expected 200 OK, got: 404 Not Found”</a></li>'
            f'<li>Better Auth: <a href="{up}{E_BA_CODE}"><code>error=invalid_code</code>, “Failed to validate authorization code”</a></li>'
            f'<li>Better Auth, after only the token address was changed: <a href="{up}{E_BA_USER}"><code>error=unable_to_get_user_info</code>, “Unable to get user info”</a></li>'
            f'<li>django-allauth: <a href="{up}{E_ALLAUTH}">“Third-Party Login Failure”</a></li>'
            f'<li>Python Social Auth (<code>social-auth-core</code>): <a href="{up}{E_SOCIAL}">“The authentication provider rejected the request.”, <code>AuthProviderError</code></a></li>'
            f'<li>Python Social Auth, the same problem with another answer from HubSpot: <a href="{up}{E_SETTING}">“Authentication configuration is invalid.”, <code>AuthConfigurationError</code></a></li>'
            f'<li>Auth.js, no error at all: <a href="{up}{E_SILENT}">users signed in without name or email</a></li></ul>')


def when(data, which: str, answer: str) -> str:
    """Dated, in the future tense, and what it means when somebody sees the text earlier."""
    return (f'<h2 id="when">When it appears</h2><p>After 16 February 2027. HubSpot says about its v1 endpoints: “{esc(Q_AFTER)}” ({link(GUIDE, "migration guide")}). It does not say which status or text they will send, so the last part of the message can be different.</p>'
            f'<p>We saw the text in {run_link(data, which, "a run of 22 December 2026")} against our own stand-in for HubSpot, which answered {answer} for v1. That was not the real HubSpot.</p>'
            '<p>Do you see it before that date? Then look for another cause first: HubSpot says that v1 stays accessible until 16 February 2027.</p>')


ENDPOINTS = [      # old, new, for what, from the changelog and the migration guide
    ("POST /oauth/v1/token", "POST /oauth/2026-03/token", "Get or refresh a token. All values go in the form body."),
    ("GET /oauth/v1/access-tokens/{token}", "POST /oauth/2026-03/token/introspect", "Who signed in. Now with client_id, client_secret, token_type_hint and token in the form body."),
    ("GET /oauth/v1/refresh-tokens/{token}", "POST /oauth/2026-03/token/introspect", "The same call, with token_type_hint=refresh_token."),
    ("DELETE /oauth/v1/refresh-tokens/{token}", "POST /oauth/2026-03/token/revoke", "Revoke a refresh token. The token goes in the form body."),
]


def endpoint_table() -> str:
    rows = "".join(f'<tr><th scope="row"><code>{esc(a)}</code></th><td data-label="New"><code>{esc(b)}</code></td><td data-label="What it does">{esc(c)}</td></tr>' for a, b, c in ENDPOINTS)
    return f'<div class="scroll"><table class="stack"><thead><tr><th scope="col">Until 16 February 2027</th><th scope="col">New</th><th scope="col">What it does</th></tr></thead><tbody>{rows}</tbody></table></div>'


# ------------------------------------------------------------------ the list of projects

def counts(data) -> dict[str, int]:
    return {k: sum(p["status"] == k for p in data["projects"]) for k in STATUS}


def pill(key: str) -> str:
    label, colour = STATUS[key]
    return f'<span class="v{" v-" + colour if colour else ""}">{label}</span>'


def projects_part(data) -> str:
    head = '<h2 id="who">Who still calls v1</h2>'
    rows = data["projects"]
    if not rows:
        return head + f'<p>List in progress. The libraries that we ran are in <a href="#results">the results</a>; we are reading the code of more SDKs, login libraries and connectors, and the list will appear here and <a href="{REPO}">in the repository</a>.</p>'
    c = counts(data)
    trs = []
    for p in rows:
        calls = "".join(f'<span class="soft">{link(f["link"], f["path"].rsplit("/", 1)[-1] + ":" + str(f["line"]))}</span>' for f in p["shown"]) + (f'<span class="soft">and {p["more"]} more</span>' if p["more"] else "")
        ships = "".join(f'<span class="soft">{esc(q["package"])} {esc(q["version"])} ({esc(q["registry"])}) {"calls v1" if q["ships_v1"] else "does not call v1" if q["ships_v1"] is False else "was not read"}</span>' for q in p.get("published") or [])
        said = "".join(f'<span class="soft">{esc(q["state"].capitalize())}: {link(q["url"], q["title"])}</span>' for q in p.get("issue_or_pr") or [])
        fix = f'<span class="soft"><a href="{FIX}#{RAN[p["id"]]}">We ran it: the fix</a></span>' if p["id"] in RAN else ""
        trs.append(f'<tr><th scope="row">{link(p["url"], p["name"])}<span class="soft">{esc(KIND.get(p["kind"], p["kind"]))}{", archived" if p.get("archived") else ""}</span>{ships}</th><td data-label="State">{pill(p["status"])}</td>'
                   f'<td data-label="Where">{calls or "–"}</td><td data-label="Note">{md(p["note"], "data")}{said}{fix}</td></tr>')
    said = ", ".join(f"{c[k]} “{STATUS[k][0]}”" for k in STATUS if c[k])
    t = data["listed"]
    twice = "next-auth is in the list twice, for version 4 and for @auth/core. " if {"authjs-core", "next-auth-v4"} <= {p["id"] for p in rows} else ""
    return (f'{head}<p>We read the code of {len(rows)} projects: {said}. {twice}This is a selection, not a list of everybody who uses v1. State on {day(t)}, {t[11:16]} UTC.</p>'
            f'<div class="scroll"><table class="stack" id="projects"><thead><tr><th scope="col">Project and latest release</th><th scope="col">State</th><th scope="col">Where we saw it</th><th scope="col">Note</th></tr></thead><tbody>\n' + "\n".join(trs) + "\n</tbody></table></div>"
            '<dl>' + "".join(f"<dt>{pill(k)}</dt><dd>{esc(data['meanings'][k])}</dd>" for k in STATUS if c[k]) + "</dl>"
            f'<p>The state is about the code in the repository. An SDK that calls v1 can also ship a newer client; then your program has to switch to that one. The latest release can be older, so it has its own line under the name where we recorded one. “Calls v1” does not say that nobody works on it: the notes link the issues and pull requests that we found.</p>'
            f'<p class="soft">Code read, not run, except the five libraries in <a href="#results">the results</a>. The whole list, with each line: {link(f"{REPO}/blob/main/data/projects.json", "projects.json")}. Is your project here and the state is wrong, or did you ship a fix? {link(REPO + "/issues", "Tell us")}.</p>')


# ------------------------------------------------------------------ pages

def home_page(data) -> str:
    title = "HubSpot OAuth v1 ends on 16 February 2027: what breaks, and tested fixes"
    desc = "HubSpot's v1 OAuth endpoints will return errors after 16 February 2027. Old and new endpoints, what users of Auth.js, next-auth, Better Auth, django-allauth and social-core will see, and fixes that we ran."
    body = f"""<h1>{title}</h1>
<p class="lead">We tested “Sign in with HubSpot” in five login libraries that still use HubSpot's v1 OAuth endpoints. We ran them against a stand-in for HubSpot. With v1 switched off, the sign-in failed in all five. With a small change it worked again.</p>
<p><strong>In a hurry?</strong> <a href="{FIX}">The fix for each library</a>. In Auth.js, next-auth 4 and Better Auth you can do it in your own configuration today.</p>
<p class="soft">Libraries as published on 22 December 2026. {AGENT}</p>
<h2 id="change">What changes, in HubSpot's words</h2>
<blockquote><p>“{esc(Q_UNTIL)}” <span class="soft">{link(CHANGELOG, "HubSpot changelog")}, 12 May 2026</span></p></blockquote>
<blockquote><p>“{esc(Q_AFTER)}” <span class="soft">{link(GUIDE, "HubSpot migration guide")}</span></p></blockquote>
<p>HubSpot does not say which status or text v1 will send. The page where the user says yes to HubSpot stays the same: “{esc(Q_SAME)}”</p>
{endpoint_table()}
<p><strong>Private apps:</strong> HubSpot's notice lists these four OAuth endpoints and does not mention private app tokens. Airbyte says about its own connector: {said(data, "airbyte_private")} Older private apps have another date: {said(data, "private_apps")}</p>
<p>All paths are on <code>https://api.hubapi.com</code>. Two things are easy to miss:</p>
<ul>
<li>A new token address is not enough. A login also asks who the user is, and that call changes its address, its method and where the token goes.</li>
<li>For a token that it does not accept, the new endpoint answers status 200 with <code>{{"active":false}}</code>. Your code must look at <code>active</code>. We saw this on the real endpoint on 22 December 2026, with a made-up token.</li>
</ul>
<h2 id="results">What a user sees</h2>
<h3>Auth.js and next-auth, as published</h3>
{result_table(data, "js", "v1 answers", "as today")}
<h3>Auth.js and next-auth with only the token address changed</h3>
{result_table(data, "js", "v1 answers", "random account id")}
<p>The first row is the dangerous one: <a href="{E_SILENT}">signed in, but as nobody</a>. It needs an error answer that is a JSON object. We ran this without a database adapter.</p>
<h3>Auth.js and next-auth with the full change</h3>
{result_table(data, "js", "Stand-in")}
<p class="soft">All results for Auth.js and next-auth: {run_link(data, "js")}. {link(f"{REPO}/blob/main/repro/js/README.md", "How it was run")}.</p>
<h3>Better Auth</h3>
{result_table(data, "js", "Configuration")}
<p class="soft">Better Auth 1.7.31 with the <code>hubspot()</code> helper of its generic OAuth plugin. Results: {run_link(data, "better")}. {link(f"{REPO}/blob/main/{README['better']}", "How it was run")}.</p>
<h3>django-allauth and Python Social Auth</h3>
{result_table(data, "py", "Library")}
<p class="soft">All Python results: {run_link(data, "py")}. {link(f"{REPO}/blob/main/repro/py/README.md", "How it was run")}.</p>
<h2 id="errors">Error messages</h2>
<p>From 16 February 2027 people will search for these texts. Each page has the exact text, the reason and the fix:</p>
{error_links("")}
<h2 id="questions">Questions</h2>
<ul class="links">{"".join(f'<li><a href="{p}">{t}</a></li>' for p, t in QUESTIONS.items())}</ul>
<h2 id="fix">How to fix it today</h2>
<ul>
<li><strong>Auth.js and next-auth 4:</strong> change the two calls in the options of the HubSpot provider. You do not need a new release. <a href="{FIX}#options">Copy the code</a>.</li>
<li><strong>Better Auth:</strong> use our changed copy of the <code>hubspot()</code> helper in your own configuration. <a href="{FIX}#better-auth">Copy the code</a>.</li>
<li><strong>django-allauth and Python Social Auth:</strong> a patch of one file. <a href="{FIX}#python">See the diffs</a>.</li>
<li><strong>Your own code:</strong> search for <code>oauth/v1/</code> and use the table above. If you use one of HubSpot's SDKs, search for <code>tokensApi</code> or <code>tokens_api</code> too: <a href="{SDK}">what to change</a>.</li>
</ul>
{projects_part(data)}
<h2 id="method">Method and limits</h2>
<ul>
<li>The runs are in GitHub Actions. They install the published package and do one full sign-in, with <code>api.hubapi.com</code> pointed at our own small server. That server is a stand-in, not HubSpot.</li>
<li>We made no real sign-in with HubSpot and have no HubSpot account. The good answers of the stand-in follow HubSpot's documentation. The error answers copy what the real endpoints sent for made-up values.</li>
<li>HubSpot does not publish how v1 will fail. Our stand-in answers 404. We also tried 401, for JavaScript a 404 with an HTML page, and for Python a 400 with an <code>error</code> field. These are guesses.</li>
<li>Not known: what the new token endpoint does with the <code>code_verifier</code> that <code>@auth/core</code> and Better Auth send (PKCE). HubSpot's {link(REF_TOKEN, "2026-03 token reference")} lists the field, and our stand-in ignores it. Also not known: whether account ids stay the same for a real account. HubSpot's guides use the same field names.</li>
<li>Not tested here: refreshing a token, database adapters (Better Auth ran with its memory database), and other versions.</li>
<li>HubSpot also has a 2026-09 version of the new endpoints, and a v3. We use 2026-03, because the changelog and the migration guide name it. <a href="{VERSIONS}">How the versions compare</a>.</li>
<li>All quotes with dates, and what the real endpoints answered to made-up values: {link(f"{REPO}/blob/main/docs/facts.md", "facts.md")}.</li>
</ul>
<h2 id="visits">How we count visits</h2>
<p>Each page loads one tiny stylesheet from jsDelivr, a public file server, so that the lab can count visits. The file changes nothing on the page. jsDelivr publishes only the number of downloads per file, and the lab sees no details about visitors. Browsers keep the file, so a second visit is usually not counted. Crawlers that load the whole page are counted too.</p>"""
    return page(data, "", "home", title, desc, body, ["HubSpot OAuth v1", "/oauth/v1/token", "/oauth/v1/access-tokens", "Auth.js", "next-auth", "Better Auth", "django-allauth", "social-auth-core"], wide=True)


def fix_page(data) -> str:
    title = "Fix HubSpot sign-in after OAuth v1: Auth.js, next-auth, Better Auth, django-allauth, social-core"
    desc = "Tested changes that move HubSpot login from /oauth/v1/token and /oauth/v1/access-tokens to the 2026-03 endpoints: code for your own configuration in Auth.js, next-auth 4 and Better Auth, and diffs for django-allauth and social-core."
    f = data["files"]
    patch = lambda p: f"{REPO}/raw/main/{p}"      # noqa: E731
    body = f"""<h1>{title}</h1>
<p class="lead">Two calls must change: the one that gets the token, and the one that asks who the user is. Below is the change for each library. We ran all of them against a stand-in for HubSpot, both with v1 on and with v1 off, and the sign-in worked.</p>
<p>You can make the change now: HubSpot's new endpoints already answer. We checked that with made-up values on 22 December 2026.</p>
<p class="soft">Runs: {run_link(data, "js", "Auth.js and next-auth")}, {run_link(data, "better", "Better Auth")}, {run_link(data, "py", "Python")}. Not tested with a real HubSpot account, so try one real sign-in before you rely on it. {AGENT}</p>
<h2 id="options">Auth.js and next-auth 4: change your own configuration</h2>
<p>This works with the published packages, <code>@auth/core</code> 0.41.3 and <code>next-auth</code> 4.24.15. Save this as <code>hubspot202603.mjs</code>:</p>
{pre(f["override"].rstrip())}
<p>Then add it to the provider that you already have:</p>
{pre('import { hubspot202603 } from "./hubspot202603.mjs"' + chr(10) * 2 + 'HubSpot({ clientId, clientSecret, ...hubspot202603 })')}
<p>Name, email and account id were the same as with v1 in our runs. <code>@auth/core</code> also sends a <code>code_verifier</code> (PKCE) to the token address. HubSpot's {link(REF_TOKEN, "2026-03 token reference")} lists <code>code_verifier</code> as a field, without a description. Our stand-in ignores it, so try one real sign-in. next-auth 5 (beta) uses the same provider from <code>@auth/core</code>, but we did not run it.</p>
<p class="note">Do not stop after the token address. With only that change, <code>@auth/core</code> can <a href="../{E_SILENT}">sign users in without name or email</a>. It depends on the answer of v1: it happened when the error was a JSON object, and not when it was an HTML page.</p>
<h2 id="authjs">The same change as a patch: <code>@auth/core</code></h2>
<p>For the published file of version 0.41.3 ({link(patch("repro/js/patch/auth-core-0.41.3.diff"), "download")}). Apply it with <code>patch -p1 -d node_modules/@auth/core &lt; auth-core-0.41.3.diff</code>. It changes only the built file <code>providers/hubspot.js</code>, not the TypeScript source.</p>
{diff(f["authcore"])}
<h2 id="next-auth">As a patch: <code>next-auth</code> 4</h2>
<p>For version 4.24.15 ({link(patch("repro/js/patch/next-auth-4.24.15.diff"), "download")}). Apply it with <code>patch -p1 -d node_modules/next-auth &lt; next-auth-4.24.15.diff</code>. This too changes only the built file <code>providers/hubspot.js</code>, not the TypeScript source.</p>
{diff(f["nextauth"])}
<h2 id="better-auth">Better Auth: change your own configuration</h2>
<p>This is for the <code>hubspot()</code> helper of the generic OAuth plugin. It works with the published package, <code>better-auth</code> 1.7.31. Save this as <code>hubspot-2026-03.mjs</code>:</p>
{pre(f["betterown"].rstrip())}
<p>Then use it where you now use <code>hubspot()</code>:</p>
{pre('import { hubspot202603 } from "./hubspot-2026-03.mjs"' + chr(10) * 2 + 'genericOAuth({ config: [ hubspot202603({ clientId, clientSecret }) ] })')}
<p>In our run, a person who had signed in before the change kept the same user and the same account. With only the token address changed and v1 switched off, the sign-in stops with <a href="../{E_BA_USER}"><code>error=unable_to_get_user_info</code></a>. Better Auth sends a <code>code_verifier</code> too, so here also: try one real sign-in.</p>
<h3>As a patch</h3>
<p>For version 1.7.31 ({link(patch("repro/js/better-auth/patch/better-auth-1.7.31.diff"), "download")}). Apply it with <code>patch -p1 -d node_modules/better-auth &lt; better-auth-1.7.31.diff</code>. It changes the built file of the helper, not the TypeScript source.</p>
{diff(f["better"])}
<h2 id="python">Python: is there a setting?</h2>
<p>Not one that is enough. In django-allauth 65.23.3 both addresses are fixed in the provider's class. social-auth-core 7.4.0 reads a setting for the token address, but not for the profile call, and that one changes its method too. We read this in the code. So you need a patch, or your own subclass with the same change. We ran the patches, not a subclass.</p>
<h2 id="allauth">django-allauth</h2>
<p>For version 65.23.3, file <code>allauth/socialaccount/providers/hubspot/views.py</code> ({link(patch("repro/py/patch/django-allauth-65.23.3.diff"), "download")}). Apply it with <code>patch -p1 -d YOUR_SITE_PACKAGES &lt; django-allauth-65.23.3.diff</code>.</p>
{diff(f["allauth"])}
<h2 id="social-core">Python Social Auth: <code>social-auth-core</code></h2>
<p>For version 7.4.0, file <code>social_core/backends/hubspot.py</code> ({link(patch("repro/py/patch/social-auth-core-7.4.0.diff"), "download")}). Apply it with <code>patch -p1 -d YOUR_SITE_PACKAGES &lt; social-auth-core-7.4.0.diff</code>.</p>
{diff(f["social"])}
<h2 id="own">Your own code</h2>
<p>From HubSpot's {link(GUIDE, "migration guide")}. We ran two of these steps: get a token, and ask who signed in. We did not run the refresh or the revoke steps.</p>
{endpoint_table()}
<p>Check <code>active</code> in the answer of the introspect call. For a made-up token the real endpoint answered status 200 with <code>{{"active":false}}</code>, so a check of the status alone does not catch it. More about <a href="../{INTROSPECT}">the new lookup</a>, <a href="../{REFRESH}">refresh tokens</a>, <a href="../{VERSIONS}">the versions</a> and <a href="../{SDK}">HubSpot's SDKs</a>.</p>
<p>Did you come here with an error message? <a href="../#errors">Find it in the list</a>.</p>"""
    return page(data, FIX, "fix", title, desc, body, ["HubSpot OAuth", "/oauth/2026-03/token", "/oauth/2026-03/token/introspect", "Auth.js", "next-auth", "Better Auth", "django-allauth", "social-auth-core"], wide=True)


def error_page(data, path: str, which: str, title: str, desc: str, lead: str, text: str, why: str, fix: str, about: list[str], dated: bool = True, answer: str = "404") -> str:
    body = f"""<h1>{esc(title)}</h1>
<p class="lead">{lead}</p>
<p class="soft">{AGENT}</p>
<h2 id="text">The exact text</h2>
{text}
{when(data, which, answer) if dated else ""}
<h2 id="why">Why</h2>
{why}
<h2 id="fix">The fix</h2>
{fix}
<p class="soft">Proof: {run_link(data, which)}, and {link(f"{REPO}/blob/main/{README[which]}", "how it was run")}. <a href="../../">What changes at HubSpot</a>, <a href="../../#errors">other error messages</a>.</p>"""
    return page(data, path, "errors", title, desc, body, about)


JS_FIX = (f'<p>Add the new addresses to the options of your HubSpot provider: <a href="../../{FIX}#options">copy the code</a>. It works with the published package, so you do not have to wait for a release. In our run the sign-in worked again, with the same name, email and account id.</p>'
          f'<p>Change both calls. With only a new token address, Auth.js can give you <a href="../../{E_SILENT}">users without name or email</a>.</p>')


def authjs_page(data) -> str:
    return error_page(
        data, E_AUTHJS, "js",
        'HubSpot sign-in in Auth.js: error=Configuration, "response" is not a conform Token Endpoint response',
        'Auth.js shows "There is a problem with the server configuration" after HubSpot login, and the log has CallbackRouteError. From 16 February 2027 the cause can be the end of HubSpot OAuth v1. The reason and the fix.',
        "When HubSpot's v1 OAuth endpoints stop, sign-in with the HubSpot provider of Auth.js will fail. In our run with <code>@auth/core</code> 0.41.3 it ended with this error. The cause is not your configuration: the provider calls an old address.",
        f"""<p>The user lands on {x("/auth/error?error=Configuration")} (status 500) and reads:</p>
{msg("Server error. There is a problem with the server configuration. Check the server logs for more information.")}
<p>The server log says:</p>
{msg("[auth][error] CallbackRouteError: Read more at https://errors.authjs.dev#callbackrouteerror" + chr(10) + '[auth][cause]: OperationProcessingError: "response" is not a conform Token Endpoint response (unexpected HTTP status code)')}
<p>The second line depends on what HubSpot will send. For status 401 with an error in JSON it was {x("ResponseBodyError: server responded with an error in the response body")}, and for a 404 with an HTML page {x('OperationProcessingError: "response" content-type must be application/json')}. The page for the user was the same.</p>""",
        "<p>The provider asks <code>https://api.hubapi.com/oauth/v1/token</code> for the token. When that address answers with an error, Auth.js stops. It shows the user a general text, so the reason is only in the log.</p>",
        JS_FIX, ["Auth.js", "@auth/core", "CallbackRouteError", "OperationProcessingError", "HubSpot OAuth v1"])


def next_page(data) -> str:
    return error_page(
        data, E_NEXT, "js",
        "HubSpot sign-in in next-auth: OAUTH_CALLBACK_ERROR expected 200 OK, got: 404 Not Found",
        'next-auth 4 sends the user back to the sign-in page with error=OAuthCallback and "Try signing in with a different account." From 16 February 2027 the cause can be the end of HubSpot OAuth v1. The reason and the fix.',
        "When HubSpot's v1 OAuth endpoints stop, sign-in with the HubSpot provider of next-auth 4 will fail. In our run with <code>next-auth</code> 4.24.15 it ended with this error. Another account does not help: the provider calls an old address.",
        f"""<p>The server log says:</p>
{msg("[next-auth][error][OAUTH_CALLBACK_ERROR]" + chr(10) + "https://next-auth.js.org/errors#oauth_callback_error expected 200 OK, got: 404 Not Found")}
<p>The user lands on {x("/api/auth/signin?error=OAuthCallback")} and reads:</p>
{msg("Try signing in with a different account.")}
<p>The end of the log line depends on what HubSpot will send. With status 401 and an error in JSON, it was the text of that error instead. The page for the user was the same.</p>""",
        "<p>The provider asks <code>https://api.hubapi.com/oauth/v1/token</code> for the token and expects status 200. With 404 and with 401, next-auth sent the user back to the sign-in page.</p>",
        JS_FIX, ["next-auth", "NextAuth.js", "OAUTH_CALLBACK_ERROR", "OAuthCallback", "HubSpot OAuth v1"])


def allauth_page(data) -> str:
    return error_page(
        data, E_ALLAUTH, "py",
        "HubSpot login in django-allauth: Third-Party Login Failure",
        "django-allauth shows “Third-Party Login Failure” with status 401 after HubSpot login, and the log does not say why. From 16 February 2027 the cause can be the end of HubSpot OAuth v1. The reason and a tested patch.",
        "When HubSpot's v1 OAuth endpoints stop, HubSpot login in django-allauth will fail. In our run with version 65.23.3 it ended on this page. The log does not name the reason, so it is easy to look in the wrong place.",
        f"""<p>The visitor gets status 401 and reads:</p>
{msg("Third-Party Login Failure" + chr(10) + "An error occurred while attempting to login via your third-party account.")}
<p>The log has one line, which does not mention HubSpot's answer:</p>
{msg("WARNING django.request: Unauthorized: /accounts/hubspot/login/callback/")}
<p>The reason is in an exception that allauth gives to the error page and to <code>on_authentication_error</code> of your adapter. In our run:</p>
{msg('''OAuth2Error: Error retrieving access token: b'{"status": "error", "message": "stand-in: no such endpoint"}\'''')}
<p>This text depends on HubSpot's answer. The part after <code>b'</code> is the answer of the server, so here it is the text of our stand-in. The page and the log line were the same for all the v1 errors that we tried: 404, 401, and 400 with an <code>error</code> field.</p>""",
        "<p>The provider asks <code>https://api.hubapi.com/oauth/v1/token</code> for the token. When that fails, allauth shows its general error page. The next call, for the profile, is on v1 too.</p>",
        f'<p>Patch one file: <a href="../../{FIX}#allauth">see the diff</a>. In our run the login worked again, with the same email and account id. The HubSpot provider has no setting for these addresses, so a change in your <code>settings.py</code> is not enough.</p>',
        ["django-allauth", "Third-Party Login Failure", "OAuth2Error", "HubSpot OAuth v1"])


def social_page(data) -> str:
    return error_page(
        data, E_SOCIAL, "py",
        "HubSpot login in Python Social Auth: AuthProviderError: The authentication provider rejected the request.",
        "social-auth-core shows “Authentication failed” with status 502 after HubSpot login and raises AuthProviderError. From 16 February 2027 the cause can be the end of HubSpot OAuth v1. The reason and a tested patch.",
        "When HubSpot's v1 OAuth endpoints stop, HubSpot login with Python Social Auth will fail. This is one of the texts that you may see, depending on HubSpot's answer. We got it with <code>social-auth-core</code> 7.4.0 when v1 answered 404 or 401 without an <code>error</code> field. The user did nothing wrong: the backend calls an old address.",
        f"""<p>With <code>social-auth-app-django</code> 8.3.0 the visitor gets status 502 and reads:</p>
{msg("Authentication failed" + chr(10) + "The authentication provider rejected the request." + chr(10) + "Please contact the site administrator for help.")}
<p>The log has this line, and the two exceptions:</p>
{msg("ERROR social: Social authentication failure: code=http_error source=provider_response stage=token_exchange status=502" + chr(10) + "social_core.exceptions.AuthProviderError: The authentication provider rejected the request." + chr(10) + "requests.exceptions.HTTPError: 404 Client Error: Not Found for url: <redacted-url>")}
<p>The library hides the address (<code>&lt;redacted-url&gt;</code>), so the log does not show that it is HubSpot's v1. If HubSpot's answer has an <code>error</code> field, you can get <a href="../../{E_SETTING}">another text, about your configuration</a>.</p>""",
        "<p>The backend asks <code>https://api.hubapi.com/oauth/v1/token</code> for the token, and <code>stage=token_exchange</code> in the log is that call. The next call, for the profile, is on v1 too.</p>",
        f'<p>Patch one file: <a href="../../{FIX}#social-core">see the diff</a>. In our run the login worked again, with the same email and account id. <a href="../../{FIX}#python">A setting alone is not enough</a>.</p>',
        ["social-auth-core", "social-auth-app-django", "Python Social Auth", "AuthProviderError", "HubSpot OAuth v1"])


def setting_page(data) -> str:
    return error_page(
        data, E_SETTING, "py",
        "HubSpot login in Python Social Auth: AuthConfigurationError: Authentication configuration is invalid.",
        "social-auth-core says “Authentication configuration is invalid.” with status 500 after HubSpot login, but your settings can be fine. From 16 February 2027 the cause can be the end of HubSpot OAuth v1. The reason and a tested patch.",
        "When HubSpot's v1 OAuth endpoints stop, HubSpot login with Python Social Auth will fail. This is one of the texts that you may see, depending on HubSpot's answer. We got it with <code>social-auth-core</code> 7.4.0 when v1 answered 400 with <code>error: invalid_request</code>. The text points at your settings, but in our run they were fine: the backend calls an old address.",
        f"""<p>With <code>social-auth-app-django</code> 8.3.0 the visitor gets status 500 and reads:</p>
{msg("Authentication failed" + chr(10) + "Authentication configuration is invalid." + chr(10) + "Please contact the site administrator for help.")}
<p>The log has this line, and the two exceptions:</p>
{msg("ERROR social: Social authentication failure: code=invalid_setting source=configuration stage=token_exchange status=500" + chr(10) + "social_core.exceptions.AuthConfigurationError: Authentication configuration is invalid." + chr(10) + "requests.exceptions.HTTPError: 400 Client Error: Bad Request for url: <redacted-url>")}
<p>If HubSpot's answer has no <code>error</code> field, the text is <a href="../../{E_SOCIAL}">“The authentication provider rejected the request.”</a> Other <code>error</code> values can give other texts. We ran only this one.</p>
<p>Why we tried this form: HubSpot's v1 token endpoint refused a made-up code like this on 22 December 2026. Whether it will look like that after the date is a guess.</p>""",
        "<p>The backend asks <code>https://api.hubapi.com/oauth/v1/token</code> for the token, and <code>stage=token_exchange</code> in the log is that call. The library reads the <code>error</code> field of the answer, and for <code>invalid_request</code> it blames the settings.</p>",
        f'<p>Patch one file: <a href="../../{FIX}#social-core">see the diff</a>. In our run the login worked again, with the same email and account id. <a href="../../{FIX}#python">A setting alone is not enough</a>.</p>',
        ["social-auth-core", "social-auth-app-django", "Python Social Auth", "AuthConfigurationError", "HubSpot OAuth v1"], answer="400 with an error field")


def silent_page(data) -> str:
    return error_page(
        data, E_SILENT, "js",
        "Auth.js signs HubSpot users in without name or email, under a new random account id",
        "You changed the HubSpot token URL in Auth.js to /oauth/2026-03/token, and users are signed in with no name and no email. There is no error in the log. Why it happens after OAuth v1 ends, and the full change.",
        "This one has no error message. If you move only the token address of the HubSpot provider to the new endpoint, <code>@auth/core</code> 0.41.3 can sign people in as a user without name or email. It depends on what v1 answers: it happens when the error is a JSON object.",
        f"""<p>There is none. In our run the user was signed in without name or email, with a random account id, and with no error in the log.</p>
<p>With <code>next-auth</code> 4.24.15 the same half change does stop the sign-in. The user is back on the sign-in page without an error code, and the log says {x("Profile id is missing in HubSpot OAuth profile response")}.</p>
<h2 id="when">When it happens</h2>
<p>After 16 February 2027, if you changed only the token address, and if v1 then answers with an error in JSON. HubSpot says that v1 calls “will begin returning errors” ({link(GUIDE, "migration guide")}), but not in which form. We saw it in {run_link(data, "js", "a run of 22 December 2026")} against our own stand-in, which answered 404 with JSON. When the stand-in answered with an HTML page, the sign-in failed with an error.</p>
<p>Until that date v1 still answers, so the half change can look fine in a test today. We did not run that case.</p>""",
        """<p>The provider makes a second call, to <code>https://api.hubapi.com/oauth/v1/access-tokens/{token}</code>, to ask who the user is. It does not look at the status of the answer. So it reads the error as a profile, finds no name, email or id in it, and Auth.js makes up a random id.</p>
<p>We ran this without a database adapter. With one, Auth.js would probably make a new user at each sign-in, because the random id never matches an earlier one. We read that in the code and did not run it.</p>""",
        f"""<p>Change the second call too, and check <code>active</code> in the answer: <a href="../../{FIX}#options">copy the code</a>. In our run the sign-in then had the same name, email and account id as with v1.</p>
<p>Did it already happen? Look for users without an email. The account id from HubSpot is a number; the random one has the form of a UUID.</p>""",
        ["Auth.js", "@auth/core", "providerAccountId", "HubSpot OAuth v1"], dated=False)


BA_FIX = (f'<p>Change both calls, the token address and the profile call. You can do it in your own configuration: <a href="../../{FIX}#better-auth">copy the code</a>. It works with the published package, so you do not have to wait for a release.</p>'
          '<p>In our run the sign-in worked again, with the same name, email and account id. A person who had signed in before the change kept the same user and the same account.</p>')


def better_code_page(data) -> str:
    return error_page(
        data, E_BA_CODE, "better",
        "HubSpot sign-in in Better Auth: error=invalid_code, Failed to validate authorization code",
        "Better Auth sends the user back with ?error=invalid_code after HubSpot login, and the code is not the problem. From 16 February 2027 the cause can be the end of HubSpot OAuth v1. The reason and a tested fix.",
        "When HubSpot's v1 OAuth endpoints stop, sign-in with the <code>hubspot()</code> helper of Better Auth will fail. In our run with <code>better-auth</code> 1.7.31 it ended with this error. The text blames the code, but the code was fine: the address that takes it was gone.",
        f"""<p>In production the user lands on {x("/api/auth/error?error=invalid_code")} and is sent from there to the home page of your app, {x("/?error=invalid_code")}. There is no message unless your app shows one. If you have set your own error page in Better Auth, the user goes there instead (we read that in the code).</p>
<p>The server log says:</p>
{msg("ERROR [Better Auth]: Failed to validate authorization code {" + chr(10) + "  status: 404," + chr(10) + "  message: 'stand-in: v1 is gone'," + chr(10) + "  statusText: 'Not Found'" + chr(10) + "}")}
<p>The part between the braces is the answer of the server, so here it is the text of our stand-in. With 401, or with a 404 that was an HTML page, that part was different and the user landed in the same place.</p>
<p>Without <code>NODE_ENV=production</code>, Better Auth shows its own page:</p>
{msg("ERROR Something went wrong CODE: invalid_code We encountered an unexpected error. Please try again or return to the home page.")}""",
        "<p>The helper asks <code>https://api.hubapi.com/oauth/v1/token</code> for the token. Better Auth uses <code>invalid_code</code> for a token request that fails, whatever the reason. So look at <code>status</code> in the log line, not at the name of the error.</p>"
        "<p>The same name can also mean a real problem with the code, the client secret or the redirect address. The log line does not show the address that was called, so look for <code>/oauth/v1/</code> in the version of the helper that you use.</p>",
        BA_FIX + f'<p>With only a new token address, the next call fails when v1 is gone: <a href="../../{E_BA_USER}"><code>error=unable_to_get_user_info</code></a>.</p>',
        ["Better Auth", "invalid_code", "generic OAuth plugin", "HubSpot OAuth v1"], answer="404 or 401")


def better_user_page(data) -> str:
    return error_page(
        data, E_BA_USER, "better",
        "HubSpot sign-in in Better Auth: error=unable_to_get_user_info, Unable to get user info",
        "You changed the HubSpot token URL in Better Auth, and now users land on ?error=unable_to_get_user_info. The profile call is still on OAuth v1, or HubSpot answered active: false. The reason and a tested fix.",
        "Better Auth got a token from HubSpot, but not the user. We saw this error in two cases with <code>better-auth</code> 1.7.31: only the token address was changed and v1 was gone, or HubSpot's new lookup answered <code>{\"active\":false}</code>.",
        f"""<p>In production the user lands on {x("/api/auth/error?error=unable_to_get_user_info")} and is sent from there to the home page of your app, {x("/?error=unable_to_get_user_info")}. If you have set your own error page in Better Auth, the user goes there instead (we read that in the code).</p>
<p>The server log has one line, without a status and without an address:</p>
{msg("ERROR [Better Auth]: Unable to get user info")}
<h2 id="when">When it appears</h2>
<p><strong>Only the token address was changed.</strong> After 16 February 2027. HubSpot says that v1 calls “will begin returning errors” ({link(GUIDE, "migration guide")}), but not in which form. We saw it in {run_link(data, "better", "a run of 22 December 2026")} against our own stand-in, which answered 404 (JSON or an HTML page) or 401 for v1. Until that date v1 still answers, so the half change can look fine in a test today. We did not run that case.</p>
<p><strong>Both calls were changed.</strong> At any time, when HubSpot does not accept the token. The new endpoint can then answer status 200 with <code>{{"active":false}}</code>, and the changed code refuses the sign-in. That is what you want: <a href="../../{INTROSPECT}">what <code>active</code> means</a>.</p>""",
        "<p>The published helper makes a second call, to <code>https://api.hubapi.com/oauth/v1/access-tokens/{token}</code>, to ask who the user is. When the answer is an error, it returns no user, and Better Auth stops the sign-in. In our run no user, account or session was saved.</p>"
        f'<p>That is safer than Auth.js, which can <a href="../../{E_SILENT}">sign people in without name or email</a> after the same half change.</p>',
        BA_FIX, ["Better Auth", "unable_to_get_user_info", "generic OAuth plugin", "HubSpot OAuth v1"], dated=False)


ERROR_PAGES = {E_AUTHJS: authjs_page, E_NEXT: next_page, E_BA_CODE: better_code_page, E_BA_USER: better_user_page, E_ALLAUTH: allauth_page, E_SOCIAL: social_page, E_SETTING: setting_page, E_SILENT: silent_page}


# ------------------------------------------------------------------ pages that answer one question; quotes and SDK facts come from docs/pages/facts.json

def said(data, key: str) -> str:
    """A quote inside a sentence, with its source."""
    q = data["facts"]["quotes"][key]
    return f'“{esc(q["text"])}” ({link(q["url"], q["page"])})'


def quote(data, key: str) -> str:
    q = data["facts"]["quotes"][key]
    return f'<blockquote><p>“{esc(q["text"])}” <span class="soft">{link(q["url"], q["page"])}</span></p></blockquote>'


def words(h: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", h))).strip()


def question_page(data, path: str, meter: str, title: str, desc: str, lead: str, parts: list[tuple[str, str, str]], about: list[str], wide=False) -> str:
    """parts: (id, heading, html). A heading that is a question goes into the FAQ data, with the first paragraph under it as the answer."""
    faq = [(title, words(lead))] if title.endswith("?") else []
    faq += [(words(h), words(re.search(r"<p>(.*?)</p>", b, re.S)[1])) for _, h, b in parts if h.endswith("?")]
    others = "".join(f'<li><a href="../{p}">{t}</a></li>' for p, t in QUESTIONS.items() if p != path)
    body = (f'<h1>{esc(title)}</h1>\n<p class="lead">{lead}</p>\n<p class="soft">HubSpot\'s pages, the SDK releases and the other sources were read on {day(data["facts"]["read"])}. {AGENT}</p>\n'
            + "\n".join(f'<h2 id="{i}">{h}</h2>\n{b}' for i, h, b in parts)
            + f'\n<h2 id="more">More</h2>\n<ul class="links">{others}<li><a href="../{FIX}">The fix for Auth.js, next-auth, Better Auth, django-allauth and Python Social Auth</a></li><li><a href="../">What changes at HubSpot, and who still calls v1</a></li></ul>')
    extra = {"@context": "https://schema.org", "@type": "FAQPage", "url": BASE + path, "mainEntity": [{"@type": "Question", "name": n, "acceptedAnswer": {"@type": "Answer", "text": a}} for n, a in faq]}
    return page(data, path, meter, title, desc, body, about, wide=wide, extra=extra if faq else None)


def sdk_table(data) -> str:
    trs = []
    for s in data["facts"]["sdks"]:
        note = f'<span class="soft">{esc(s["first_note"])}</span>' if s["first_note"] else ""
        old = "".join(f'<span class="soft"><code>{esc(n)}</code></span>' for n in s["old"]["names"])
        trs.append(f'<tr><th scope="row">{esc(s["name"])}<span class="soft">{link(s["registry_url"], s["package"])} ({esc(s["registry"])})</span></th>'
                   f'<td data-label="First release with v3">{esc(s["first"])}<span class="soft">{day(s["first_date"])}, {link(s["changelog"], "changelog")}</span>{note}</td><td data-label="Latest">{esc(s["latest"])}</td>'
                   f'<td data-label="Still on v1">{old}</td><td data-label="New"><code>{esc(s["new"]["name"])}</code></td><td data-label="Old ones marked as deprecated">{esc(s["deprecated"])}</td></tr>')
    return ('<div class="scroll"><table class="stack" id="sdks"><thead><tr><th scope="col">SDK</th><th scope="col">First release with v3</th><th scope="col">Latest</th><th scope="col">Still on v1</th><th scope="col">New</th><th scope="col">Old ones marked as deprecated?</th></tr></thead><tbody>\n'
            + "\n".join(trs) + "\n</tbody></table></div>")


def sdk_run_table(data) -> str:
    """What the runs of repro/sdk/ showed, one row for each SDK; the texts are in docs/pages/facts.json."""
    new = data["facts"]["new_sdks"]
    ts = new["list"][0]
    rows = [(s["name"], s["registry_url"], s["package"], s["latest"], s["ran"]) for s in data["facts"]["sdks"]]
    rows.append((ts["name"] + ", the new SDK", ts["registry_url"], ts["package"], new["ran"]["version"], new["ran"]))
    trs = "".join(
        f'<tr><th scope="row">{esc(name)}<span class="soft">{link(url, package)} {esc(version)}</span></th>'
        f'<td data-label="Code, refresh, revoke">Work</td>'
        f'<td data-label="Lookup of a token that is not active"><code>{esc(ran["inactive"])}</code>' + (f'<span class="soft">{esc(ran["means"])}</span>' if ran.get("means") else "") + "</td>"
        f'<td data-label="Old calls when v1 is gone">{esc(ran["gone"])}</td>'
        f'<td data-label="Our run">{link(REPO + "/actions/runs/" + ran["run"], "run " + ran["run"])}<span class="soft">{esc(ran["runtime"])}</span></td></tr>\n'
        for name, url, package, version, ran in rows)
    return ('<div class="scroll"><table class="stack" id="runs"><thead><tr><th scope="col">SDK</th><th scope="col">Code, refresh, revoke</th><th scope="col">Lookup of a token that is not active</th><th scope="col">Old calls when v1 is gone</th><th scope="col">Our run</th></tr></thead><tbody>\n'
            + trs + "</tbody></table></div>")


def failed_sdk_table(data) -> str:
    """The new SDKs whose OAuth calls failed in the runs of repro/sdk/*-alpha/."""
    new = data["facts"]["new_sdks"]
    listed = {s["name"].lower(): s for s in new["list"]}
    trs = "".join(
        f'<tr><th scope="row">{esc(listed[x["id"]]["name"])}<span class="soft">{link(listed[x["id"]]["registry_url"], listed[x["id"]]["package"])} {esc(x["version"])}</span></th>'
        f'<td data-label="What it sends">{esc(x["sends"])}</td>'
        f'<td data-label="What your code gets"><code>{esc(x["error"])}</code><span class="soft">{esc(x["status"])}</span></td>'
        f'<td data-label="Inactive token, with your own form"><code>{esc(x["own_form"])}</code><span class="soft">{esc(x["means"])}</span></td>'
        f'<td data-label="Our run">{link(REPO + "/actions/runs/" + x["run"], "run " + x["run"])}<span class="soft">{esc(x["runtime"])}</span></td></tr>\n'
        for x in new["failed"])
    return ('<div class="scroll"><table class="stack" id="alphas"><thead><tr><th scope="col">New SDK (alpha)</th><th scope="col">What it sends</th><th scope="col">What your code gets</th><th scope="col">Inactive token, with your own form</th><th scope="col">Our run</th></tr></thead><tbody>\n'
            + trs + "</tbody></table></div>")


def new_sdk_list(data) -> str:
    return "<ul>" + "".join(f'<li>{esc(s["name"])}: {link(s["registry_url"], s["package"])} {esc(s["latest"])} ({esc(s["registry"])}, {day(s["date"])})</li>' for s in data["facts"]["new_sdks"]["list"]) + "</ul>"


NODE_OLD = """// before: POST /oauth/v1/token
const tokens = await hubspotClient.oauth.tokensApi.create(
  'authorization_code',
  code,
  YOUR_REDIRECT_URI,
  YOUR_CLIENT_ID,
  YOUR_CLIENT_SECRET,
)

// before: GET /oauth/v1/access-tokens/{token}
const info = await hubspotClient.oauth.accessTokensApi.get(tokens.accessToken)"""
NODE_NEW = """// after: POST /oauth/v3/token
const tokens = await hubspotClient.oauth.v3.advancedApi.getToken(
  undefined, undefined, undefined, // three assertion fields, not used here
  YOUR_CLIENT_ID,
  YOUR_CLIENT_SECRET,
  code,
  undefined, // codeVerifier, only if you use PKCE
  'authorization_code',
  YOUR_REDIRECT_URI,
)

// after: POST /oauth/v3/token/introspect
const info = await hubspotClient.oauth.v3.advancedApi.introspectToken(
  YOUR_CLIENT_ID, YOUR_CLIENT_SECRET, tokens.accessToken, 'access_token',
)"""
NODE_REFRESH = """const tokens = await hubspotClient.oauth.v3.advancedApi.getToken(
  undefined, undefined, undefined,
  YOUR_CLIENT_ID,
  YOUR_CLIENT_SECRET,
  undefined, // code
  undefined, // codeVerifier
  'refresh_token',
  undefined, // redirectUri
  YOUR_REFRESH_TOKEN,
)"""
PY_OLD = """# before: POST /oauth/v1/token
tokens = api_client.oauth.tokens_api.create(
    grant_type="authorization_code",
    redirect_uri=REDIRECT_URI,
    client_id=CLIENT_ID,
    client_secret=CLIENT_SECRET,
    code=code,
)

# before: GET /oauth/v1/access-tokens/{token}
info = api_client.oauth.access_tokens_api.get(tokens.access_token)"""
PY_NEW = """# after: POST /oauth/v3/token
tokens = api_client.oauth.v3.advanced_api.get_token(
    grant_type="authorization_code",
    redirect_uri=REDIRECT_URI,
    client_id=CLIENT_ID,
    client_secret=CLIENT_SECRET,
    code=code,
)

# after: POST /oauth/v3/token/introspect
info = api_client.oauth.v3.advanced_api.introspect_token(
    client_id=CLIENT_ID,
    client_secret=CLIENT_SECRET,
    token=tokens.access_token,
    token_type_hint="access_token",
)"""


PHP_NEW = """// after: POST /oauth/v3/token
$api = $hubspot->oauth()->v3()->advancedApi();
$tokens = $api->getToken(
    client_id: CLIENT_ID,
    client_secret: CLIENT_SECRET,
    code: $code,
    grant_type: 'authorization_code',
    redirect_uri: REDIRECT_URI,
);

// after: POST /oauth/v3/token/introspect
$info = $api->introspectToken(CLIENT_ID, CLIENT_SECRET, $tokens->getAccessToken(), 'access_token');"""
RUBY_NEW = """# after: POST /oauth/v3/token
api = client.oauth.v3.advanced_api
tokens = api.get_token(
  grant_type: 'authorization_code',
  redirect_uri: REDIRECT_URI,
  client_id: CLIENT_ID,
  client_secret: CLIENT_SECRET,
  code: code
)

# after: POST /oauth/v3/token/introspect
info = api.introspect_token(
  client_id: CLIENT_ID,
  client_secret: CLIENT_SECRET,
  token: tokens.access_token,
  token_type_hint: 'access_token'
)
raise 'HubSpot did not confirm this token' unless info&.active # info is nil when the token is not active"""


def sdk_page(data) -> str:
    sdks = {s["id"]: s for s in data["facts"]["sdks"]}
    node = sdks["node"]
    new_sdks = data["facts"]["new_sdks"]
    return question_page(
        data, SDK, "sdk",
        "Will HubSpot's SDKs move to the new OAuth endpoints? Do I need to stop using them?",
        "HubSpot's Node, Python, PHP and Ruby clients now have an oauth.v3 client, but the old tokensApi calls still go to OAuth v1. Which release you need, and the old and the new call side by side.",
        "You do not have to stop using HubSpot's SDK, but a new release alone does not save you. The Node, Python, PHP and Ruby clients got a second OAuth client, <code>oauth.v3</code>, in October and November 2026. The old calls are still there and still go to v1. You must change your own code. HubSpot\'s new SDKs for Python, PHP and Ruby, still alpha versions, are not a way out yet: <a href=\"#dated\">they could not get or refresh a token in our run</a>.",
        [("releases", "Which release do I need?",
          f'<p>At least the one under “First release with v3”. The release before it has no v3 client: we read {", ".join(esc(s["name"] + " " + s["before"]) for s in sdks.values())} too.</p>'
          + sdk_table(data)
          + '<p class="soft">Read in the published packages. The dates are those of the package registry, and for PHP that of the release on GitHub. The changelogs for Python and Ruby say 27 October. Read the changelog before you upgrade: some of these releases change other things too, and the Node client asks for Node 22 or later. For Node take 14.1.3 or later: in 14.1.1, <code>revokeToken</code> fails on HubSpot\'s empty answer.</p>'),
         ("ran", "What happened when we ran them",
          "<p>We ran the OAuth calls of the latest releases on 23 December 2026: get tokens for a code, refresh a token, look up a token, revoke one. HubSpot was a stand-in that we wrote, so this shows what the SDKs do, not what HubSpot does.</p>"
          + sdk_run_table(data)
          + '<p>The lookup is the difference that matters. For a made-up token, HubSpot answered status 200 with only <code>{"active":false}</code>, and we gave that answer to each SDK. Whether HubSpot answers the same for a real token that expired, we do not know.</p>'
          '<p>HubSpot\'s new SDKs for Python, PHP and Ruby are not in this table, because <a href="#dated">they could not get, refresh or look up a token</a>.</p>'
          f'<p class="soft">“Work” means: a good code and a good refresh token gave tokens, a bad one ended in an error of the SDK with status 400, and the revocation gave no error. The lookup of an active token gave its details in all five. When v1 was gone, our stand-in answered 404; HubSpot has not said what v1 will answer. {link(REPO + "/tree/main/repro/sdk#readme", "All calls and results")}.</p>'),
         ("mine", "Does this touch my code?",
          "<p>Yes, if your code uses one of the names under “Still on v1”: they get a token, refresh a token, or ask whom a token belongs to. These calls go to the endpoints that HubSpot ends on 16 February 2027.</p>"
          "<p>If you only give the SDK an access token, look at the code that gets that token. The calls for contacts, deals and so on are not part of this change. They have other dates.</p>"),
         ("node", "Node.js: the old call and the new call",
          pre(NODE_OLD) + pre(NODE_NEW)
          + "<p>Look at the order. The new method takes eleven values by position, and the client id is the fourth. The lookup now needs your client id and secret. The names in the answer, such as <code>accessToken</code>, <code>user</code> and <code>hubId</code>, stay the same.</p>"
          "<p>To refresh a token:</p>" + pre(NODE_REFRESH)
          + f'<p class="note">For a made-up token, HubSpot answered only <code>{{"active":false}}</code>. With that answer <code>introspectToken</code> of {esc(node["latest"])} does not give you <code>active: false</code>. It throws <code>TypeError: typeMap[type].getAttributeTypeMap is not a function</code> ({link(SDK_RUN, "our run")}, against a stand-in for HubSpot). Put the call in a <code>try</code>, and do not sign anybody in after an exception. {link(REPO + "/blob/main/repro/sdk/README.md#what-you-can-do-now", "A lookup that gives you the plain answer")}.</p>'
          f'<p class="note"><code>getToken</code> throws the same <code>TypeError</code> when the answer has no field <code>token_use</code>. HubSpot\'s {link(REF_TOKEN, "2026-03 token reference")} lists that field as always present, but the example answer in its {link(V3_GUIDE, "v3 guide")} does not have it. We have not seen a real answer from <code>/oauth/v3/token</code>. So try one real sign-in and one refresh before you release the change.</p>'),
         ("python", "Python: the old call and the new call",
          pre(PY_OLD) + pre(PY_NEW)
          + '<p>To refresh a token, use <code>grant_type="refresh_token"</code> with <code>refresh_token</code>, <code>client_id</code> and <code>client_secret</code>. Check <code>info.active</code> before you trust the rest.</p>'
          "<p>The new client raises its own exception class: <code>from hubspot.oauth.v3 import ApiException</code>. An <code>except</code> with the class from <code>hubspot.oauth</code> does not catch it.</p>"
          "<p>For a token that is not active, <code>info.active</code> is <code>False</code>. Do not look at <code>info.token_use</code> then: the SDK fills it with <code>refresh_token</code> by itself.</p>"),
         ("php", "PHP: the new call",
          pre(PHP_NEW)
          + "<p>To refresh a token: <code>getToken(client_id: …, client_secret: …, grant_type: 'refresh_token', refresh_token: …)</code>. Use the names, because the order of the values is not the one of the old <code>create</code>. Check <code>$info->getActive()</code>.</p>"
          "<p>The new client throws <code>HubSpot\\Client\\Oauth\\V3\\ApiException</code>. The old one throws <code>HubSpot\\Client\\Oauth\\ApiException</code>.</p>"),
         ("ruby", "Ruby: the new call, and why the lookup returns nil",
          pre(RUBY_NEW)
          + '<p class="note">For the answer <code>{"active":false}</code>, <code>introspect_token</code> returns <code>nil</code>. Then <code>info.active</code> ends in <code>NoMethodError: undefined method `active\' for nil:NilClass</code> (the text of Ruby 3.2). So write <code>info&amp;.active</code>, and take <code>nil</code> as “not active”.</p>'
          "<p>To refresh a token, use <code>grant_type: 'refresh_token'</code> with <code>refresh_token</code>, <code>client_id</code> and <code>client_secret</code>. <code>get_token</code> returns <code>nil</code> too, without an error, when the answer has no field <code>token_use</code>. So stop if <code>tokens</code> is <code>nil</code>, before you save anything.</p>"
          "<p>The Ruby client wants an access token or a key before it makes any call, also the one that gets the first token. We passed a made-up text. The SDK sends that text as an <code>Authorization</code> header. The real HubSpot gave the same answer, status 400, to a made-up refresh with and without such a header.</p>"
          '<p class="soft">The examples are adapted from the README and the source of the releases in the table. We ran the same calls against our stand-in, and nothing with a real HubSpot app. The <code>raise</code> line in the Ruby example is ours and was not part of the run.</p>'),
         ("dated", "Will the SDKs call /oauth/2026-03/?",
          "<p>The older SDKs for Node, Python, PHP and Ruby do not, in the releases that we read: their new client calls <code>/oauth/v3/</code>. But HubSpot has a second set of SDKs, and those call <code>/oauth/2026-03/</code>. They are alpha versions.</p>"
          + new_sdk_list(data)
          + f'<p>The README of the first one says that it provides {said(data, "new_sdk")}. We ran that one: a code, a refresh and a lookup work against our stand-in, and a token that is not active gives a plain <code>active: false</code>.</p>'
          "<p><strong>We ran the ones for Python, PHP and Ruby too, and they could not get, refresh or look up a token.</strong> HubSpot wants the fields of these calls as a form. These three SDKs do not send that form:</p>"
          + failed_sdk_table(data)
          + f'<p>In the run, a good code, a good refresh token and an active token all ended in the error of the table. HubSpot was a stand-in again, but its two refusals are the ones that the real HubSpot gave us on 23 December 2026 for made-up values: status 415 for JSON, status 400 for an empty form. The same lookup as a form got status 200. The revocation does not send the form either. Ruby stops there with the same error. Python and PHP gave no error, but our stand-in does not check the fields of a revocation, so we cannot say what HubSpot does with it. {link(REPO + "/blob/main/docs/facts.md", "What we sent and got")}.</p>'
          f'<p>The SDKs for Go and Java send JSON too. We read that in their code and did not run them. For Go, somebody {link(new_sdks["go_issue"]["url"], "reported it to HubSpot")} on {day(new_sdks["go_issue"]["date"])}: status 415 for JSON, status 200 for a form.</p>'
          f'<p>If you want one of these three SDKs all the same, make the form yourself and send it with <code>client.post</code> (Python) or <code>client.request</code> (PHP, Ruby). In our run that gave the tokens for a code and for a refresh. {link(REPO + "/blob/main/repro/sdk/README.md#send-the-form-yourself", "The code")}. Look at the table before you check <code>active</code>: for a token that is not active, PHP and Ruby then give you plain data, not an object of the SDK. And keep the text of the Ruby error out of your logs: it has your client secret in it.</p>'
          "<p>The new SDKs are other packages, and the calls look different, so this is a change of library, not an update.</p>"
          "<p>A contributor to the PHP SDK wrote about the dated versions on 9 December 2026, without a name for the new SDK:</p>"
          + quote(data, "php_sdk")
          + f'<p>For the older Node SDK the question is open. An issue in HubSpot\'s repository asks: {said(data, "node_question")} It had no comment when we looked.</p>'),
         ("enough", "Is v3 good enough?",
          f'<p>For 16 February 2027, as far as we can see, yes: HubSpot\'s notice lists four v1 endpoints and no v3 endpoint, and we found no date on which v3 OAuth calls stop. But HubSpot ends the support for v3 in September 2027, and it says: {said(data, "no_step")}</p>'
          "<p>So you have three ways:</p><ul><li><strong>Use <code>oauth.v3</code> of the SDK now</strong>, and move again before September 2027.</li>"
          "<li><strong>Use the new SDK for TypeScript and JavaScript</strong> (<a href=\"#dated\">above</a>) for the login. It calls 2026-03 today, but it is an alpha version. The new ones for Python, PHP and Ruby are no choice for the login yet, unless you send the form yourself.</li>"
          f'<li><strong>Get the token without the SDK</strong>, from the dated address (<a href="../{FIX}#own">the calls</a>), and give it to the SDK: <code>hubspotClient.setAccessToken(…)</code> in Node, <code>api_client.access_token = …</code> in Python.</li></ul>'
          f'<p>On HubSpot\'s plan, 2026-03 loses its support in September 2027 too, the same month as v3. So the new SDK does not save you a later update. <a href="../{VERSIONS}">v3, 2026-03 or 2026-09</a> compares the versions.</p>')],
        ["@hubspot/api-client", "hubspot-api-client", "hubspot/api-client", "tokensApi", "HubSpot OAuth v1"], wide=True)


REFRESH_CURL = """curl --request POST \\
  --url https://api.hubapi.com/oauth/2026-03/token \\
  --header 'content-type: application/x-www-form-urlencoded' \\
  --data 'grant_type=refresh_token&refresh_token=REFRESH_TOKEN&client_id=CLIENT_ID&client_secret=CLIENT_SECRET'"""


def refresh_page(data) -> str:
    return question_page(
        data, REFRESH, "refresh",
        "Do existing HubSpot refresh tokens keep working after OAuth v1, or must users connect again?",
        "HubSpot does not say in plain words whether refresh tokens from OAuth v1 work on /oauth/2026-03/token. What its guide says, what Airbyte reports from a real refresh on both, and how to test it.",
        "HubSpot does not say it in plain words. What its guide says points to yes, and Airbyte reports that the same refresh request worked on the old and on the new address. We could not test it, because we have no HubSpot account. Try one refresh yourself before you change everything.",
        [("says", "What HubSpot says",
          quote(data, "only_backend") + quote(data, "refresh_logic")
          + "<p>So the page where the user says yes does not change, and for the refresh HubSpot asks you to change the address.</p>"),
         ("not", "What HubSpot does not say",
          "<p>We read the migration guide and the changelog entry about v1. Neither says that a refresh token from v1 works on the new address, and neither says that users must install the app again.</p>"),
         ("airbyte", "What Airbyte reports",
          f"<p>Airbyte is changing its HubSpot connector from v1 to 2026-03. These are its tests, not ours, and its bots wrote the reports:</p>"
          f'<ul><li>With real test credentials: {said(data, "airbyte_grant")}.</li>'
          f'<li>On a production connection, the old and the new build read the same data: {said(data, "airbyte_records")}. Airbyte says that the new build knows only the 2026-03 address, and concludes that HubSpot accepts the refresh there.</li></ul>'
          "<p>The reports do not say through which address the refresh tokens were first made. The pull request was still open when we looked.</p>"),
         ("test", "How can I test it?",
          "<p>Refresh one token of your own app on the new address and compare the answer with the one from v1. Take a test account if you have one. This is the call from HubSpot's migration guide:</p>"
          + pre(REFRESH_CURL)
          + "<p>Save the <code>refresh_token</code> from each answer, not only the <code>access_token</code>. And do not cut tokens to a fixed length:</p>" + quote(data, "token_size")
          + f'<p>Our sign-in runs of the login libraries do not cover the refresh. For HubSpot\'s SDKs we did run it, against a stand-in for HubSpot: <a href="../{SDK}#ran">the refresh works through <code>oauth.v3</code></a> in Node, Python, PHP and Ruby. That shows that the SDKs send the four fields that HubSpot\'s guide asks for. It does not show what HubSpot does with an old token. With HubSpot\'s new SDKs for Python, PHP and Ruby, which are alpha versions, <a href="../{SDK}#dated">the refresh failed</a>.</p>'),
         ("bad", "I get BAD_REFRESH_TOKEN. Is that the end of v1?",
          "<p>Before 16 February 2027, probably not: HubSpot says that v1 stays accessible until then. Airbyte got the same <code>400 BAD_REFRESH_TOKEN</code> for old test tokens on v1 and on 2026-03, so a new address does not repair such a token.</p>"
          "<p>We saw the same with a made-up refresh token on 23 December 2026: the real addresses <code>/oauth/v1/token</code>, <code>/oauth/v3/token</code>, <code>/oauth/2026-03/token</code> and <code>/oauth/2026-09/token</code> all answered status 400, <code>BAD_REFRESH_TOKEN</code>, “missing or invalid refresh token”.</p>"
          f'<p>HubSpot\'s guide shows this status with the text {said(data, "bad_refresh")}. After 16 February 2027, look first if the address in your log has <code>/oauth/v1/</code> in it.</p>')],
        ["HubSpot refresh token", "/oauth/v1/token", "/oauth/2026-03/token", "BAD_REFRESH_TOKEN"])


INTROSPECT_CURL = """curl --request POST \\
  --url https://api.hubapi.com/oauth/2026-03/token/introspect \\
  --header 'Content-Type: application/x-www-form-urlencoded' \\
  --data 'client_id=YOUR_CLIENT_ID' \\
  --data 'client_secret=YOUR_CLIENT_SECRET' \\
  --data 'token_type_hint=access_token' \\
  --data 'token=THE_TOKEN'"""
MISSING = "Invalid request. The following x-www-form-urlencoded parameters are required: client_id, client_secret, token"


def introspect_page(data) -> str:
    sdks = {s["id"]: s for s in data["facts"]["sdks"]}
    mistakes = [
        ("The path without <code>/token/</code>", f'HubSpot\'s {link(V3_GUIDE, "v3 guide")} has <code>/oauth/v3/token/introspect</code>, but its own changelog uses a short form: {said(data, "short_path")} We did not try the short one. Does your lookup answer 404? Then look at the path first.'),
        ("A <code>GET</code>, with the token in the address or in an <code>Authorization: Bearer</code> header", "In v1 the lookup was a <code>GET</code> with the token in the address. The new one is a <code>POST</code>, and the token goes into the form."),
        ("A field with the name <code>access_token</code>", f'The field is <code>token</code>, for both kinds of token. HubSpot\'s v3 guide lists <code>access_token</code> and <code>refresh_token</code> instead. Its {link(REF_INTROSPECT, "API reference")} and its {link(GUIDE, "migration guide")} say <code>token</code>.'),
        ("A JSON body", "The reference lists one format, <code>application/x-www-form-urlencoded</code>. We sent the fields as JSON, with made-up values, on 23 December 2026: status 415, “Unsupported Media Type”."),
        ("Only the status is checked", 'A made-up token got status 200. Check <code>active</code>.'),
    ]
    fields = [
        ("user, user_id, hub_id, hub_domain", "Same names as in v1. <code>user</code> is the email address in HubSpot's examples. The reference does not list <code>user</code> and <code>hub_domain</code> as always present."),
        ("app_id, scopes, expires_in, token, signed_access_token", "Same names as in v1."),
        ("active, client_id, token_use, is_private_distribution", "New."),
        ("token_type", "Was <code>access</code>, now <code>Bearer</code>."),
    ]
    rows = lambda head, items, code=False: (f'<div class="scroll"><table class="stack"><thead><tr><th scope="col">{head[0]}</th><th scope="col">{head[1]}</th></tr></thead><tbody>'      # noqa: E731
                                            + "".join(f'<tr><th scope="row">{", ".join(f"<code>{n}</code>" for n in a.split(", ")) if code else a}</th><td data-label="{head[1]}">{b}</td></tr>' for a, b in items) + "</tbody></table></div>")
    return question_page(
        data, INTROSPECT, "introspect",
        "HubSpot token introspect: the right path, the form fields, and the answer active: false",
        "HubSpot's new token lookup is POST /oauth/2026-03/token/introspect with client_id, client_secret, token_type_hint and token as form fields. What comes back, why status 200 is not enough, and five mistakes to avoid.",
        "The path is <code>/oauth/2026-03/token/introspect</code>, with <code>/token/</code> in it. It is a <code>POST</code> with form fields, and the token goes into the field <code>token</code>. For a token that HubSpot does not accept, the status can still be 200, so check <code>active</code>.",
        [("request", "What do I send?",
          "<p>Four form fields: your client id, your client secret, the token, and a hint that says which kind of token it is. The hint is <code>access_token</code> or <code>refresh_token</code>.</p>"
          + pre(INTROSPECT_CURL)
          + f'<p>This follows the example in HubSpot\'s {link(GUIDE, "migration guide")}. When we left out the client id and secret on 22 December 2026, the real endpoint answered status 400 with this text:</p><pre class="wrap"><code>{esc(MISSING)}</code></pre>'),
         ("active", "Why do I get status 200 with active: false?",
          '<p>It means that HubSpot does not see the token as active. On 22 December 2026 the real endpoint answered a made-up app and a made-up token with status 200 and only <code>{"active":false}</code>.</p>'
          "<p>So stop the sign-in when <code>active</code> is not true. A check of the status alone lets a bad token through. We do not know what a real token gets when the client secret is wrong: we tried only made-up values.</p>"
          f'<p>In our runs against a stand-in for HubSpot, the changed libraries refused such a token: {run_link(data, "js", "Auth.js and next-auth")}, {run_link(data, "better", "Better Auth")}, {run_link(data, "py", "django-allauth and Python Social Auth")}. <a href="../{FIX}">The code with the check</a>.</p>'
          f'<p>Do you use one of HubSpot\'s SDKs? With this answer, the <code>oauth.v3</code> lookup of <code>@hubspot/api-client</code> {sdks["node"]["latest"]} for Node throws a <code>TypeError</code>, and the one of <code>hubspot-api-client</code> {sdks["ruby"]["latest"]} for Ruby returns <code>nil</code>. The same clients for Python and PHP give <code>active</code> as false, and so does HubSpot\'s new <code>@hubspot/sdk</code>, an alpha version. <a href="../{SDK}#ran">What we ran</a>. The new alpha SDKs for Python, PHP and Ruby do not send the form, so <a href="../{SDK}#dated">their lookup fails</a> for a good token too.</p>'),
         ("fields", "Which fields come back?",
          f'<p>For an access token, the names that a login needs are the same as in v1: <code>user</code>, <code>user_id</code>, <code>hub_id</code> and <code>hub_domain</code>.</p>{rows(("Field", "Compared with v1"), fields, True)}'
          f'<p>HubSpot\'s migration guide writes some names in another way, such as <code>tokenType</code>, <code>clientId</code> and <code>appId</code>. The {link(REF_INTROSPECT, "API reference")} and the example answers in the {link(LATEST_GUIDE, "2026-09 guide")} have <code>token_type</code>, <code>client_id</code> and <code>app_id</code>.</p>'),
         ("mistakes", "Mistakes to avoid", rows(("What", "What to do"), mistakes)
          + "<p>Did you go back to v1 because the new lookup did not work? That helps only until 16 February 2027.</p>")],
        ["/oauth/2026-03/token/introspect", "/oauth/v3/token/introspect", "HubSpot token introspection", "/oauth/v1/access-tokens"])


def versions_page(data) -> str:
    rows = [      # version, who names it, HubSpot's plan, what we tried
        ("v3", f'HubSpot\'s guides for new apps: {link(PLATFORM_GUIDE, "Working with OAuth")} and the {link(QUICKSTART, "quickstart")}. The <a href="../{SDK}">older SDKs</a> call it with <code>oauth.v3</code>.', "Unsupported after September 2027", "A lookup with made-up values: 200 <code>{\"active\":false}</code>"),
        ("2026-03", f'The {link(CHANGELOG, "v1 notice")} and the {link(GUIDE, "migration guide")}. HubSpot\'s <a href="../{SDK}#dated">new SDKs</a>, still alpha versions, call it. In our runs against a stand-in, the one for TypeScript got tokens there, and those for Python, PHP and Ruby did not', "Unsupported from September 2027", "The same answer to the same lookup. <a href=\"../\">Our sign-in runs</a> with the fix use this version, against a stand-in. Our patches for the source code of Better Auth, Auth.js and next-auth use 2026-09, tested with a mock of HubSpot"),
        ("2026-09", f'The newest {link(LATEST_GUIDE, "OAuth guide")} and API reference', "Unsupported from March 2028", "The same answer to the same lookup. A made-up code at its token address: status 400, with the same fields and texts as on 2026-03"),
    ]
    trs = "".join(f'<tr><th scope="row"><code>/oauth/{v}/</code></th><td data-label="Who names it">{a}</td><td data-label="HubSpot\'s plan">{b}</td><td data-label="What we tried">{c}</td></tr>' for v, a, b, c in rows)
    return question_page(
        data, VERSIONS, "versions",
        "HubSpot OAuth: v3, 2026-03 or 2026-09? Which version to use after v1",
        "HubSpot's v1 notice names /oauth/2026-03/, its newest guide shows 2026-09, and its guide for new apps still shows v3. How long each one has support, what differs, and which one to take.",
        "Take a dated version. HubSpot's notice about the end of v1 names 2026-03, and we ran our fixes with it. HubSpot plans to support 2026-09 for six months longer. v3 is still there, but HubSpot tells you not to use it as a step in between.",
        [("compare", "The three versions",
          f'<div class="scroll"><table class="stack" id="versions"><thead><tr><th scope="col">Version</th><th scope="col">Who names it</th><th scope="col">HubSpot\'s plan</th><th scope="col">What we tried</th></tr></thead><tbody>{trs}</tbody></table></div>'
          f'<p class="soft">The plan for v3 is from the {link(LEGACY, "changelog of 15 September 2026")}, the plan for the dated versions from the picture on the {link(VERSIONING, "versioning page")}. The made-up values went to the real endpoints on 22 and 23 December 2026.</p>'),
         ("dated", "2026-03 or 2026-09?",
          "<p>Neither is part of the v1 shutdown on 16 February 2027. We compared HubSpot's reference pages for the token call and for the lookup: between 2026-03 and 2026-09 only the address, the version and internal ids differ. The fields are the same.</p>"
          "<p>2026-03 is the version in the migration guide, but on HubSpot's plan it loses its support in the same month as v3, September 2027. 2026-09 has support until March 2028. If you take 2026-09, do a full sign-in and a refresh first, because our sign-in runs do not cover it.</p>"
          f'<p>HubSpot\'s rule: {said(data, "eighteen_months")}. So this will come back. Put the version in one place in your code.</p>'),
         ("unsupported", "Does “unsupported” mean that the calls stop?",
          f'<p>Not by itself. HubSpot says about unsupported versions: {said(data, "may_still_work")}</p><p>For v1 to v3 it says: {said(data, "unsupported")}</p><p>We found no date on which v3 OAuth calls stop. For v1 OAuth it is different: there HubSpot says that calls will return errors after 16 February 2027.</p>'
          f'<p>For apps in HubSpot\'s Marketplace there is one more reason: {said(data, "certification")}</p>'),
         ("why", "Why do some HubSpot pages show v3?",
          "<p>v3 came first, in January 2026. The dated versions came later.</p><p>HubSpot's own texts, by date:</p>"
          f'<ul><li>27 January 2026: {said(data, "short_path")}</li><li>7 May 2026: {said(data, "listing_v3")} But the addresses that this entry lists are <code>/oauth/2026-03/</code>.</li>'
          f'<li>12 May 2026: the {link(CHANGELOG, "notice about v1")} names <code>/oauth/2026-03/</code>.</li><li>15 September 2026: {said(data, "no_step")}</li></ul>'
          f'<p>The guide for apps on the new developer platform still says: {said(data, "platform_v3")}. The migration guide says to people who are on v3 already: {said(data, "from_v3")}</p>')],
        ["/oauth/v3/token", "/oauth/2026-03/token", "/oauth/2026-09/token", "HubSpot date-based versioning"], wide=True)


QUESTION_PAGES = {SDK: sdk_page, REFRESH: refresh_page, INTROSPECT: introspect_page, VERSIONS: versions_page}


# ------------------------------------------------------------------ build

def line_link(repo: str, c: dict) -> str:
    if c.get("url"):
        return c["url"]
    if repo.startswith("https://github.com/"):
        return f"{repo}/blob/{c['sha']}/{c['path']}#L{c['line']}"
    if repo.startswith("https://codeberg.org/"):
        return f"{repo}/src/commit/{c['sha']}/{c['path']}#L{c['line']}"
    return repo


def projects(root: Path) -> tuple[list[dict], str, dict]:
    """data/projects.json in the order of the table, the time of the list, and what each state means."""
    f = root / "data/projects.json"
    if not f.exists():
        return [], "", {}
    raw = json.loads(f.read_text(encoding="utf-8"))
    order, out = list(STATUS), []
    for p in raw["projects"]:
        if p["status"] not in STATUS:
            raise SystemExit(f"data/projects.json: {p['id']} has the unknown status {p['status']!r}")
        url = p["repo"] if p["repo"].startswith("https://") else f"https://github.com/{p['repo']}"
        name = re.sub(r"^https://(github\.com|codeberg\.org|wordpress\.org/plugins)/", "", url)
        calls = [{**c, "link": line_link(url, c)} for c in p.get("files") or []]
        out.append({**p, "url": url, "name": name, "shown": calls[:3], "more": max(0, len(calls) - 3), "note": p.get("note") or ""})
    out.sort(key=lambda p: (order.index(p["status"]), -(p.get("stars") or 0)))
    return out, raw["as_of"], raw["statuses"]


def load(root: Path = ROOT, checked: str = "") -> dict:
    read = lambda p: (root / p).read_text(encoding="utf-8")      # noqa: E731
    rows, listed, meanings = projects(root)
    js = read("repro/js/README.md")
    return {"js": js, "better": re.split(r"\n## ", js.split("\n## Better Auth\n")[1])[0], "facts": json.loads(read("docs/pages/facts.json")), "py": read("repro/py/README.md"), "projects": rows, "listed": listed, "meanings": meanings,
            "checked": checked or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "files": {"override": read("repro/js/variants/options-override.mjs"), "authcore": read("repro/js/patch/auth-core-0.41.3.diff"), "nextauth": read("repro/js/patch/next-auth-4.24.15.diff"),
                      "betterown": read("repro/js/better-auth/patch/hubspot-2026-03.mjs"), "better": read("repro/js/better-auth/patch/better-auth-1.7.31.diff"),
                      "allauth": read("repro/py/patch/django-allauth-65.23.3.diff"), "social": read("repro/py/patch/social-auth-core-7.4.0.diff")}}


def build(out: Path, root: Path = ROOT, checked: str = "") -> list[str]:
    data = load(root, checked)
    pages = {"": home_page(data), FIX: fix_page(data), **{path: make(data) for path, make in {**QUESTION_PAGES, **ERROR_PAGES}.items()}}
    shutil.rmtree(out, ignore_errors=True)
    for path, text in pages.items():
        (out / path).mkdir(parents=True, exist_ok=True)
        (out / path / "index.html").write_text(text, encoding="utf-8")
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                     + "".join(f"<url><loc>{BASE}{p}</loc><lastmod>{PAGES_CHANGED}</lastmod></url>\n" for p in pages) + "</urlset>\n", encoding="utf-8")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {BASE}sitemap.xml\n", encoding="utf-8")
    (out / ".nojekyll").write_text("")
    return list(pages)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--out", default=str(ROOT / "_site"))
    a.add_argument("--checked", default="", help="the time in the footer; now if empty")
    a = a.parse_args()
    if a.checked and not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", a.checked):
        raise SystemExit("--checked wants a time like 2026-12-23T00:10:00Z")
    print(len(build(Path(a.out), checked=a.checked)), "pages")
