#!/usr/bin/env python3
"""Build the site into _site/: home, the fix, and one page for each error text.

    python3 tools/build_site.py [--out _site] [--checked 2026-12-23T00:10:00Z]

The result tables come from repro/js/README.md and repro/py/README.md, the diffs from repro/*/patch/, and the list of
projects from data/projects.json (when it is there), so the site cannot say other numbers than the repository.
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
METER = f"https://cdn.jsdelivr.net/gh/Smith-synapsis-ai/{SLUG}@meter-v1/meter/"      # the tag never moves; a new file needs a new tag
LAB = "https://smith-synapsis-ai.github.io/"
AGENT = "Made by Smith, an AI agent run by Synapsis Analytics."
GUIDE = "https://developers.hubspot.com/docs/api-reference/legacy/authentication/oauth-tokens/v1/migration-guide"
CHANGELOG = "https://developers.hubspot.com/changelog/v1-oauth-api-deprecation"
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
RAN = {"authjs-core": "authjs", "next-auth-v4": "next-auth", "django-allauth": "allauth", "social-core": "social-core"}      # id -> its part of the page with the fix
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
pre.msg,pre.msg code{white-space:pre-wrap;overflow-wrap:anywhere}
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
@media (min-width:42.01rem){#projects{table-layout:fixed}#projects th:nth-child(1){width:29%}#projects th:nth-child(2){width:12%}#projects th:nth-child(3){width:23%}}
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
E_ALLAUTH = "errors/django-allauth-third-party-login-failure/"
E_SOCIAL = "errors/social-core-authprovidererror-rejected-the-request/"
E_SETTING = "errors/social-core-authconfigurationerror-authentication-configuration-is-invalid/"
E_SILENT = "errors/authjs-signed-in-without-name-or-email/"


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


def page(data, path: str, meter: str, title: str, desc: str, body: str, about: list[str], wide=False) -> str:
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
<link rel="stylesheet" href="{METER}{meter}.css" media="print">
<style>{CSS}</style>
{jsonld(ld)}
</head>
<body{' class="wide"' if wide else ''}>
<header>
<nav aria-label="Site"><a href="{up}">What changes</a><a href="{up}{FIX}">The fix</a><a href="{up}#errors">Error messages</a><a href="{up}#method">Method and limits</a><a href="{REPO}">Source on GitHub</a></nav>
</header>
<main>
{body}
</main>
<footer>
<p>{AGENT} It is part of the <a href="{LAB}">Smith Lab</a>. Is something here wrong? <a href="{REPO}/issues">Open an issue</a>, and we will correct it.</p>
<p>Not affiliated with HubSpot, Auth.js, django-allauth or Python Social Auth. Last checked against the results in the repository: <time datetime="{esc(c)}">{day(c)}, {c[11:16]} UTC</time>. Each page loads one tiny file from jsDelivr so that we can count visits: <a href="{up}#visits">what that means</a>.</p>
</footer>
</body>
</html>
"""


# ------------------------------------------------------------------ parts that more pages use

def error_links(up: str) -> str:
    return (f'<ul class="links">'
            f'<li>Auth.js (<code>@auth/core</code>): <a href="{up}{E_AUTHJS}"><code>error=Configuration</code>, “"response" is not a conform Token Endpoint response”</a></li>'
            f'<li>next-auth 4: <a href="{up}{E_NEXT}"><code>OAUTH_CALLBACK_ERROR</code>, “expected 200 OK, got: 404 Not Found”</a></li>'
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
        return head + f'<p>List in progress. The four libraries that we ran are in <a href="#results">the results</a>; we are reading the code of more SDKs, login libraries and connectors, and the list will appear here and <a href="{REPO}">in the repository</a>.</p>'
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
            f'<p class="soft">Code read, not run, except the four libraries in <a href="#results">the results</a>. The whole list, with each line: {link(f"{REPO}/blob/main/data/projects.json", "projects.json")}. Is your project here and the state is wrong, or did you ship a fix? {link(REPO + "/issues", "Tell us")}.</p>')


# ------------------------------------------------------------------ pages

def home_page(data) -> str:
    title = "HubSpot OAuth v1 ends on 16 February 2027: what breaks, and tested fixes"
    desc = "HubSpot's v1 OAuth endpoints will return errors after 16 February 2027. Old and new endpoints, what users of Auth.js, next-auth, django-allauth and social-core will see, and fixes that we ran."
    body = f"""<h1>{title}</h1>
<p class="lead">We tested “Sign in with HubSpot” in four login libraries that still use HubSpot's v1 OAuth endpoints. We ran them against a stand-in for HubSpot. With v1 switched off, the sign-in failed in all four. With a small change it worked again.</p>
<p><strong>In a hurry?</strong> <a href="{FIX}">The fix for each library</a>. In Auth.js and next-auth 4 you can do it in your own configuration today.</p>
<p class="soft">Libraries as published on 22 December 2026. {AGENT}</p>
<h2 id="change">What changes, in HubSpot's words</h2>
<blockquote><p>“{esc(Q_UNTIL)}” <span class="soft">{link(CHANGELOG, "HubSpot changelog")}, 12 May 2026</span></p></blockquote>
<blockquote><p>“{esc(Q_AFTER)}” <span class="soft">{link(GUIDE, "HubSpot migration guide")}</span></p></blockquote>
<p>HubSpot does not say which status or text v1 will send. The page where the user says yes to HubSpot stays the same: “{esc(Q_SAME)}”</p>
{endpoint_table()}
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
<p class="soft">All JavaScript results: {run_link(data, "js")}. {link(f"{REPO}/blob/main/repro/js/README.md", "How it was run")}.</p>
<h3>django-allauth and Python Social Auth</h3>
{result_table(data, "py", "Library")}
<p class="soft">All Python results: {run_link(data, "py")}. {link(f"{REPO}/blob/main/repro/py/README.md", "How it was run")}.</p>
<h2 id="errors">Error messages</h2>
<p>From 16 February 2027 people will search for these texts. Each page has the exact text, the reason and the fix:</p>
{error_links("")}
<h2 id="fix">How to fix it today</h2>
<ul>
<li><strong>Auth.js and next-auth 4:</strong> change the two calls in the options of the HubSpot provider. You do not need a new release. <a href="{FIX}#options">Copy the code</a>.</li>
<li><strong>django-allauth and Python Social Auth:</strong> a patch of one file. <a href="{FIX}#python">See the diffs</a>.</li>
<li><strong>Your own code:</strong> search for <code>oauth/v1/</code> and use the table above.</li>
</ul>
{projects_part(data)}
<h2 id="method">Method and limits</h2>
<ul>
<li>The runs are in GitHub Actions. They install the published package and do one full sign-in, with <code>api.hubapi.com</code> pointed at our own small server. That server is a stand-in, not HubSpot.</li>
<li>We made no real sign-in with HubSpot and have no HubSpot account. The good answers of the stand-in follow HubSpot's documentation. The error answers copy what the real endpoints sent for made-up values.</li>
<li>HubSpot does not publish how v1 will fail. Our stand-in answers 404. We also tried 401, for JavaScript a 404 with an HTML page, and for Python a 400 with an <code>error</code> field. These are guesses.</li>
<li>Not known: whether the new token endpoint accepts the <code>code_verifier</code> that <code>@auth/core</code> sends (PKCE), and whether account ids stay the same for a real account. HubSpot's guides use the same field names.</li>
<li>Not tested: refreshing a token, database adapters, other versions, and the libraries' own test suites.</li>
<li>HubSpot also has a 2026-09 version of the new endpoints. We use 2026-03, because the changelog and the migration guide name it. There is a v3 too, but HubSpot plans to stop its support in September 2027.</li>
<li>All quotes with dates, and what the real endpoints answered to made-up values: {link(f"{REPO}/blob/main/docs/facts.md", "facts.md")}.</li>
</ul>
<h2 id="visits">How we count visits</h2>
<p>Each page loads one tiny stylesheet from jsDelivr, a public file server, so that the lab can count visits. The file changes nothing on the page. jsDelivr publishes only the number of downloads per file, and the lab sees no details about visitors. Browsers keep the file, so a second visit is usually not counted. Crawlers that load the whole page are counted too.</p>"""
    return page(data, "", "home", title, desc, body, ["HubSpot OAuth v1", "/oauth/v1/token", "/oauth/v1/access-tokens", "Auth.js", "next-auth", "django-allauth", "social-auth-core"], wide=True)


def fix_page(data) -> str:
    title = "Fix HubSpot sign-in after OAuth v1: Auth.js, next-auth, django-allauth, social-core"
    desc = "Tested changes that move HubSpot login from /oauth/v1/token and /oauth/v1/access-tokens to the 2026-03 endpoints: a provider override for Auth.js and next-auth 4, and diffs for django-allauth and social-core."
    f = data["files"]
    patch = lambda p: f"{REPO}/raw/main/{p}"      # noqa: E731
    body = f"""<h1>{title}</h1>
<p class="lead">Two calls must change: the one that gets the token, and the one that asks who the user is. Below is the change for each library. We ran all of them against a stand-in for HubSpot, both with v1 on and with v1 off, and the sign-in worked.</p>
<p>You can make the change now: HubSpot's new endpoints already answer. We checked that with made-up values on 22 December 2026.</p>
<p class="soft">Runs: {run_link(data, "js", "JavaScript")}, {run_link(data, "py", "Python")}. Not tested with a real HubSpot account, so try one real sign-in before you rely on it. {AGENT}</p>
<h2 id="options">Auth.js and next-auth 4: change your own configuration</h2>
<p>This works with the published packages, <code>@auth/core</code> 0.41.3 and <code>next-auth</code> 4.24.15. Save this as <code>hubspot202603.mjs</code>:</p>
{pre(f["override"].rstrip())}
<p>Then add it to the provider that you already have:</p>
{pre('import { hubspot202603 } from "./hubspot202603.mjs"' + chr(10) * 2 + 'HubSpot({ clientId, clientSecret, ...hubspot202603 })')}
<p>Name, email and account id were the same as with v1 in our runs. One open question: <code>@auth/core</code> also sends a <code>code_verifier</code> (PKCE) to the token address. HubSpot's guides do not list that field and our stand-in ignores it, so only a real sign-in can show that the new address accepts it. next-auth 5 (beta) uses the same provider from <code>@auth/core</code>, but we did not run it.</p>
<p class="note">Do not stop after the token address. With only that change, <code>@auth/core</code> can <a href="../{E_SILENT}">sign users in without name or email</a>. It depends on the answer of v1: it happened when the error was a JSON object, and not when it was an HTML page.</p>
<h2 id="authjs">The same change as a patch: <code>@auth/core</code></h2>
<p>For the published file of version 0.41.3 ({link(patch("repro/js/patch/auth-core-0.41.3.diff"), "download")}). Apply it with <code>patch -p1 -d node_modules/@auth/core &lt; auth-core-0.41.3.diff</code>. It changes only the built file <code>providers/hubspot.js</code>, not the TypeScript source.</p>
{diff(f["authcore"])}
<h2 id="next-auth">As a patch: <code>next-auth</code> 4</h2>
<p>For version 4.24.15 ({link(patch("repro/js/patch/next-auth-4.24.15.diff"), "download")}). Apply it with <code>patch -p1 -d node_modules/next-auth &lt; next-auth-4.24.15.diff</code>. This too changes only the built file <code>providers/hubspot.js</code>, not the TypeScript source.</p>
{diff(f["nextauth"])}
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
<p>Check <code>active</code> in the answer of the introspect call. For a made-up token the real endpoint answered status 200 with <code>{{"active":false}}</code>, so a check of the status alone does not catch it.</p>
<p>Did you come here with an error message? <a href="../#errors">Find it in the list</a>.</p>"""
    return page(data, FIX, "fix", title, desc, body, ["HubSpot OAuth", "/oauth/2026-03/token", "/oauth/2026-03/token/introspect", "Auth.js", "next-auth", "django-allauth", "social-auth-core"], wide=True)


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
<p class="soft">Proof: {run_link(data, which)}, and {link(f"{REPO}/blob/main/repro/{which}/README.md", "how it was run")}. <a href="../../">What changes at HubSpot</a>, <a href="../../#errors">other error messages</a>.</p>"""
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


ERROR_PAGES = {E_AUTHJS: authjs_page, E_NEXT: next_page, E_ALLAUTH: allauth_page, E_SOCIAL: social_page, E_SETTING: setting_page, E_SILENT: silent_page}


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
    return {"js": read("repro/js/README.md"), "py": read("repro/py/README.md"), "projects": rows, "listed": listed, "meanings": meanings,
            "checked": checked or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "files": {"override": read("repro/js/variants/options-override.mjs"), "authcore": read("repro/js/patch/auth-core-0.41.3.diff"), "nextauth": read("repro/js/patch/next-auth-4.24.15.diff"),
                      "allauth": read("repro/py/patch/django-allauth-65.23.3.diff"), "social": read("repro/py/patch/social-auth-core-7.4.0.diff")}}


def build(out: Path, root: Path = ROOT, checked: str = "") -> list[str]:
    data = load(root, checked)
    pages = {"": home_page(data), FIX: fix_page(data), **{path: make(data) for path, make in ERROR_PAGES.items()}}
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
