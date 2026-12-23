#!/usr/bin/env python3
"""Write the README section "Who still calls v1" from data/projects.json.

    python3 tools/readme_table.py           # rewrite the section in README.md
    python3 tools/readme_table.py --check   # exit 1 if README.md is out of date

Standard library only. Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data/projects.json"
README = ROOT / "README.md"
START, END = "<!-- who:start (made by tools/readme_table.py) -->", "<!-- who:end -->"
STATUS = {"calls-v1": "Calls v1", "moved": "Moved", "not-affected": "Not affected", "unclear": "Unclear"}
KIND = {"login-library": "Login libraries", "sdk": "HubSpot client libraries", "connector": "Connectors and integration tools",
        "other": "Other", "sample": "Samples"}


def which(p: dict) -> str:
    """The kinds of call in the code: token, profile (token info), revoke."""
    out = []
    for f in p["files"]:
        u = f["url_called"]
        if p["status"] == "calls-v1" and "/oauth/v1/" not in u:
            continue
        name = ("revoke" if f["method"] == "DELETE" or u.endswith("/revoke")
                else "token info" if "access-tokens" in u or "refresh-tokens" in u or "introspect" in u else "token")
        if name not in out:
            out.append(name)
    return ", ".join(sorted(out, key=["token", "token info", "revoke"].index))


def released(p: dict) -> str:
    if not p["published"]:
        return "no release" if p.get("no_release") else "not checked"
    return "<br>".join(f"{x['package']} {x['version']}: {'v1' if x['ships_v1'] else 'no v1'}" for x in p["published"])


def size(p: dict) -> str:
    if p.get("active_installs"):
        return f"{p['active_installs']:,}+ installs"
    return f"{p['stars']:,}"


def row(p: dict) -> str:
    url = p["repo"] if p["repo"].startswith("https://") else f"https://github.com/{p['repo']}"
    name = p["repo"].removeprefix("https://").removeprefix("codeberg.org/").removeprefix("wordpress.org/plugins/")
    if p["id"] in ("next-auth-v4", "authjs-core"):
        name += " (next-auth 4)" if p["id"] == "next-auth-v4" else " (@auth/core)"
    return f"| [{name}]({url}) | {size(p)} | {STATUS[p['status']]} | {which(p)}{' (' + p['limit'] + ')' if p.get('limit') else ''} | {released(p)} |"


def section(data: dict) -> str:
    rows = data["projects"]
    c = Counter(p["status"] for p in rows)
    counts = ", ".join(f"{label.lower()} {c[s]}" for s, label in STATUS.items() if c[s])
    out = [START, f"## Who still calls v1 (as of {data['as_of'].replace('T', ' ').replace('Z', ' UTC')})", "",
           f"We read the code of {len(rows)} projects: {counts}. next-auth is in the list twice, for version 4 and for @auth/core. This is not a complete list: a project that is missing here may be affected too.", "",
           "- **Calls v1**: the code on the default branch still calls at least one v1 endpoint. For a client library that also ships a newer client, programs have to switch to the newer one.",
           "- **Moved**: the code calls v3 or a dated version (2026-03, 2026-09), and we found no v1 call.",
           "- **Not affected**: a v1 URL is there, but the project itself does not use it.", "",
           "\"Released\" says whether the newest release we looked at contains v1 calls; \"no release\" means there is no package or version to install, only the repository. Code lines, commits, notes and known issues for each project: [data/projects.json](data/projects.json). "
           "The code was read, not run; the four libraries we did run are in [repro/](repro/). Stars say how known a project is, not how many people use HubSpot with it.", ""]
    for kind, title in KIND.items():
        part = [p for p in rows if p["kind"] == kind]
        if part:
            out += [f"### {title}", "", "| Project | GitHub stars | Status | Calls | Released |", "|---|---|---|---|---|"]
            out += [row(p) for p in sorted(part, key=lambda p: (list(STATUS).index(p["status"]), -(p["stars"] or p.get("active_installs") or 0)))]
            out.append("")
    return "\n".join(out + ["Something wrong or missing? Open an issue in this repository.", END])


def render(readme: str, data: dict) -> str:
    if START in readme:
        before, rest = readme.split(START, 1)
        return before + section(data) + rest.split(END, 1)[1]
    return readme.rstrip() + "\n\n" + section(data) + "\n"


if __name__ == "__main__":
    old = README.read_text(encoding="utf-8")
    new = render(old, json.loads(DATA.read_text(encoding="utf-8")))
    if "--check" in sys.argv:
        sys.exit(0 if new == old else "README.md is out of date: run python3 tools/readme_table.py")
    README.write_text(new, encoding="utf-8")
