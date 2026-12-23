"""The built site: exact error texts, counts, links, and what each page must say.
Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab)."""
import html
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_site as b  # noqa: E402

WHEN = "2026-12-23T00:10:00Z"
AGENT = "Made by Smith, an AI agent run by Synapsis Analytics"


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("s") / "_site"
    return {p: (out / p / "index.html").read_text() for p in b.build(out, checked=WHEN)}, out


def shown(text: str) -> str:
    """The words of a page as a reader sees them."""
    return html.unescape(re.sub(r"<[^>]+>", "", text.split("<main>")[1].split("</main>")[0]))


def exact_texts(text: str) -> list[str]:
    """Each line of the blocks and words that the page marks as an exact error text."""
    found = re.findall(r'<pre class="msg"><code>(.*?)</code></pre>|<code class="x">(.*?)</code>', text, re.S)
    return [line for block, word in found for line in html.unescape(block or word).split("\n")]


def test_exact_texts_are_in_the_readmes_letter_for_letter(site):
    pages, _ = site
    readmes = {w: (ROOT / f"repro/{w}/README.md").read_text() for w in ("js", "py")}
    # the runs of Better Auth compare each redirect with this file, letter for letter
    readmes["better"] = readmes["js"] + (ROOT / "repro/js/better-auth/expect.json").read_text()
    seen = 0
    for p, text in pages.items():
        lines = exact_texts(text)
        if p in b.ERROR_PAGES:
            assert lines, p
        which = "py" if p in (b.E_ALLAUTH, b.E_SOCIAL, b.E_SETTING) else "better" if p in (b.E_BA_CODE, b.E_BA_USER) else "js"
        for line in lines:
            # a page of the site can start with a heading that the README puts in the same sentence, so each line is looked up alone
            assert line in readmes[which], (p, line)
            seen += 1
    assert seen >= 15


def test_titles_and_links_of_error_texts(site):
    """The error texts in titles and in the list on the home page, which have no mark."""
    pages, _ = site
    want = {b.E_AUTHJS: ("error=Configuration", '"response" is not a conform Token Endpoint response'), b.E_NEXT: ("OAUTH_CALLBACK_ERROR", "expected 200 OK, got: 404 Not Found"),
            b.E_BA_CODE: ("error=invalid_code", "Failed to validate authorization code"), b.E_BA_USER: ("error=unable_to_get_user_info", "Unable to get user info"),
            b.E_ALLAUTH: ("Third-Party Login Failure",), b.E_SOCIAL: ("AuthProviderError", "The authentication provider rejected the request."), b.E_SETTING: ("AuthConfigurationError", "Authentication configuration is invalid."), b.E_SILENT: ("without name or email",)}
    both = "".join((ROOT / f"repro/{w}/README.md").read_text() for w in ("js", "py"))
    assert set(want) == set(b.ERROR_PAGES)
    for p, texts in want.items():
        title = html.unescape(re.search("<title>(.*)</title>", pages[p])[1])
        for t in texts:
            assert t in title and t in both, (p, t)
        assert f'href="{p}"' in pages[""]


def test_every_page(site):
    pages, out = site
    assert len(pages) == 14 and set(pages) == {"", b.FIX, *b.QUESTION_PAGES, *b.ERROR_PAGES}
    titles, descs = set(), set()
    for p, text in pages.items():
        assert AGENT in shown(text) and AGENT in text.split("<footer>")[1] and "Not affiliated with HubSpot" in text, p
        assert text.count("<h1>") == 1 and "None" not in shown(re.sub(r"<pre>.*?</pre>", "", text, flags=re.S)) and "{b." not in text, p
        assert f'<link rel="canonical" href="{b.BASE}{p}">' in text, p
        assert text.count(b.METER) == 1 and "23 December 2026, 00:10 UTC" in text and f'href="{b.REPO}"' in text, p
        titles.add(re.search("<title>(.*)</title>", text)[1])
        desc = html.unescape(re.search('<meta name="description" content="(.*?)">', text)[1])
        assert 80 <= len(desc) <= 260, (p, len(desc))
        descs.add(desc)
        ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)[1])
        assert ld["url"] == b.BASE + p
        for href in re.findall(r'<a href="([^"]+)"', text):
            if href.startswith("https://"):
                continue
            path, _, frag = href.partition("#")
            target = (out / p / path).resolve()
            target = target / "index.html" if target.is_dir() else target
            assert target.exists(), f"{p}: {href}"
            assert not frag or f'id="{frag}"' in target.read_text(), f"{p}: {href}"
        for ref in re.findall(rf'href="{re.escape(b.REPO)}/blob/main/([^"#]+)"', text):      # files that we link to are here
            assert (ROOT / ref).exists() or ref == "data/projects.json", (p, ref)
    assert len(titles) == len(descs) == len(pages)
    assert (out / "sitemap.xml").read_text().count("<loc>") == len(pages) and "Sitemap:" in (out / "robots.txt").read_text()


def test_meter_files_exist(site):
    pages, _ = site
    for text in pages.values():
        tag, name = re.search(re.escape(b.METER) + r"(meter-v\d+)/meter/([a-z]+)\.css", text).groups()
        assert (ROOT / "meter" / f"{name}.css").exists() and tag == b.METER_TAG[name]


def test_result_tables_have_every_row_of_the_readmes(site):
    pages, _ = site
    home = pages[""]
    for w in ("js", "py"):
        run = re.search(r"actions/runs/(\d+)", (ROOT / f"repro/{w}/README.md").read_text())[1]
        assert run in home
        for t in b.tables((ROOT / f"repro/{w}/README.md").read_text()):
            if t[0][0] in ("v1 answers", "Stand-in", "Library", "Configuration"):
                for row in t[1:]:
                    cells = [html.unescape(re.sub(r"<[^>]+>", "", b.md(c, f"repro/{w}"))) for c in row]
                    assert "".join(cells) in shown(home), row
    assert "**" not in shown(home)


def test_diffs_and_override_are_the_files_that_ran(site):
    pages, _ = site
    text = shown(pages[b.FIX])
    for f in ("repro/js/variants/options-override.mjs", "repro/js/patch/auth-core-0.41.3.diff", "repro/js/patch/next-auth-4.24.15.diff", "repro/js/better-auth/patch/hubspot-2026-03.mjs",
              "repro/js/better-auth/patch/better-auth-1.7.31.diff", "repro/py/patch/django-allauth-65.23.3.diff", "repro/py/patch/social-auth-core-7.4.0.diff"):
        assert (ROOT / f).read_text().rstrip() in text, f


def check_projects(home: str, rows: list[dict]) -> None:
    """Every number about the list is the number counted in data/projects.json."""
    part = home.split('id="who"')[1].split("<h2")[0]
    c = {k: sum(p["status"] == k for p in rows) for k in b.STATUS}
    assert sum(c.values()) == len(rows)
    lead = shown("<main>" + part.split("<div")[0] + "</main>")
    assert f"code of {len(rows)} projects" in lead and "None" not in part
    said = {label: int(n) for n, label in re.findall(r"(\d+) “([^”]+)”", lead)}
    assert said == {b.STATUS[k][0]: n for k, n in c.items() if n}
    table = part.split("<tbody>")[1].split("</tbody>")[0]
    assert table.count('<th scope="row">') == len(rows)
    for k, n in c.items():
        assert table.count(f">{b.STATUS[k][0]}</span></td>") == n, k


def test_project_counts_match_the_data(site):
    pages, _ = site
    f = ROOT / "data/projects.json"
    if not f.exists():
        assert "List in progress" in pages[""]
        return
    raw = json.loads(f.read_text())
    check_projects(pages[""], raw["projects"])


def test_the_count_check_can_fail(site):
    """Positive control: the same check with one row more must go red."""
    f = ROOT / "data/projects.json"
    if not f.exists():
        pytest.skip("no list yet")
    raw = json.loads(f.read_text())
    rows = raw["projects"]
    with pytest.raises(AssertionError):
        check_projects(site[0][""], rows + [rows[0]])


def test_careful_words(site):
    """HubSpot does not say how v1 will fail, and nothing here was run with the real HubSpot."""
    pages, _ = site
    for p, text in pages.items():
        t = shown(text)
        assert "stand-in" in t, p
        assert not re.search(r"(HubSpot|v1) (returns|will return|answers with) (a )?404", t), p
    for p in b.ERROR_PAGES:
        t = shown(pages[p])
        assert "After 16 February 2027" in t and b.Q_AFTER[-22:] in t, p
        assert "not the real HubSpot" in t or "against our own stand-in" in t, p
    assert "We made no real sign-in with HubSpot" in shown(pages[""]) and "Not tested with a real HubSpot account" in shown(pages[b.FIX])


def test_conditions_that_the_blind_check_asked_for(site):
    pages, _ = site
    t = shown(pages[b.E_SILENT])
    assert "it happens when the error is a JSON object" in t and "HTML page, the sign-in failed" in t and "without a database adapter" in t and "did not run it" in t
    for p in (b.E_SOCIAL, b.E_SETTING):
        assert "one of the texts that you may see, depending on HubSpot's answer" in shown(pages[p]), p
    assert shown(pages[b.FIX]).count("only the built file providers/hubspot.js, not the TypeScript source") == 2


def test_quotes_of_hubspot_are_in_the_facts():
    facts = (ROOT / "docs/facts.md").read_text()
    for q in (b.Q_UNTIL, b.Q_AFTER, b.Q_SAME):
        assert q in facts, q


def test_each_line_link_names_a_commit(site):
    pages, _ = site
    part = pages[""].split('id="projects"')[1].split("</table>")[0]
    for href in re.findall(r'href="(https://(?:github\.com|codeberg\.org)/[^"]+#L\d+)"', part):
        assert re.search(r"/(blob|commit)/[0-9a-f]{40}/", href), href
    assert part.count("We ran it: the fix") == len(b.RAN) == 5


# ------------------------------------------------------------------ the pages that answer one question

FACTS = json.loads((ROOT / "docs/pages/facts.json").read_text())


def flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def test_question_pages_are_linked_and_quote_their_sources(site):
    pages, _ = site
    used = set()
    for p in b.QUESTION_PAGES:
        assert f'href="{p}"' in pages[""] and "stand-in" in shown(pages[p]), p
        assert "were read on 23 December 2026" in shown(pages[p]), p
    for k, q in FACTS["quotes"].items():
        assert q["url"].startswith("https://") and q["page"], k
        for p, text in pages.items():
            if f"“{q['text']}”" in shown(text):
                assert b.link(q["url"], q["page"]) in text, (p, k)      # a quote never stands without its source
                used.add(k)
    assert used == set(FACTS["quotes"]) - {"v1_until"}      # v1_until is Q_UNTIL without the stop
    assert FACTS["quotes"]["v1_until"]["text"] in b.Q_UNTIL


def test_faq_data_says_what_the_page_says(site):
    pages, _ = site
    for p in b.QUESTION_PAGES:
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', pages[p], re.S)
        assert len(blocks) == 2, p
        faq = json.loads(blocks[1])
        assert faq["@type"] == "FAQPage" and faq["mainEntity"], p
        for q in faq["mainEntity"]:
            assert q["name"].endswith("?") and q["name"] in flat(shown(pages[p])), (p, q["name"])
            assert q["acceptedAnswer"]["text"] in flat(shown(pages[p])), (p, q["name"])


def test_sdk_page_has_the_facts_of_each_sdk(site):
    pages, _ = site
    text = pages[b.SDK]
    table = text.split('id="sdks"')[1].split("</table>")[0]
    assert table.count('<th scope="row">') == len(FACTS["sdks"]) == 4
    for s, row in zip(FACTS["sdks"], table.split("<tbody>")[1].split("</tr>")):
        row = html.unescape(row)
        for part in (s["package"], s["first"], s["latest"], b.day(s["first_date"]), s["new"]["name"], s["deprecated"], s["first_note"], *s["old"]["names"], s["registry_url"], s["changelog"]):
            assert part in row, (s["id"], part)
        for ref in (*s["old"]["files"], s["new"]["file"]):      # the line in the release that shows the address
            assert re.fullmatch(r"\S+\.(js|py|php|rb):\d+", ref), ref
    t = shown(text)
    assert "/oauth/v3/" in t and "A contributor to the PHP SDK wrote" in t and "HubSpot was a stand-in that we wrote" in t
    readme = (ROOT / "repro/sdk/README.md").read_text()      # the run of the Node client: same run, same error text
    assert b.SDK_RUN in text and b.SDK_RUN in readme
    assert "TypeError: typeMap[type].getAttributeTypeMap is not a function" in t and "TypeError: typeMap[type].getAttributeTypeMap is not a function" in readme
    assert "token_use" in t and "try one real sign-in" in t
    assert "tokensApi.create(" in t and "advanced_api.get_token(" in t and "introspect_token(" in t
    assert t.count("getToken(") == 4      # Node: sign-in and refresh; PHP: the same


def outcome(expect: str, words: str) -> dict:
    """The result that expect.json, which the run was compared with, has for the one call with these words."""
    cases = json.loads((ROOT / expect).read_text())
    cases = cases.get("both", cases)
    hits = [c["result"] for name, c in cases.items() if re.fullmatch(words, name)]
    assert len(hits) == 1, (expect, words, len(hits))
    return hits[0]


def test_sdk_run_table_says_what_the_runs_showed(site):
    pages, _ = site
    new = FACTS["new_sdks"]
    ran = [{"id": s["id"], "version": s["latest"], **s["ran"]} for s in FACTS["sdks"]] + [new["ran"]]
    rows = pages[b.SDK].split('id="runs"')[1].split("<tbody>")[1].split("</table>")[0].split("</tr>")[:-1]
    assert len(rows) == len(ran) == 5
    readme = (ROOT / "repro/sdk/README.md").read_text()
    for r, row in zip(ran, rows):
        assert r["run"] in readme and f'actions/runs/{r["run"]}' in row and r["version"] in row and r["version"] in readme, r["id"]
        assert f"<code>{b.esc(r['inactive'])}</code>" in row and b.esc(r["gone"]) in row, r["id"]
        got = outcome(r["expect"], r'introspect_?[tT]oken, \{"active":false\}')
        if r["id"] == "node":
            assert r["inactive"] == f'{got["threw"]}: {got["message"]}' and "code" not in got
        elif r["id"] == "ruby":
            assert got == {"returned": "nil"} and r["inactive"] == "nil"
        else:
            assert got["value"]["active"] is False and r["inactive"].lower().endswith("false"), r["id"]
        if r["id"] in ("python", "php"):      # the SDK's own filling, not HubSpot's answer
            assert f'token_use = "{got["value"]["token_use"]}"' in r["means"], r["id"]
        for kind in ("access", "refresh"):
            assert outcome(r["expect"], rf"introspect_?[tT]oken, active {kind} token")["value"]["active"] is True, r["id"]
        # "Work": a good code and a good refresh token give tokens, bad ones the error class with 400, no error for revoke
        for good in ("good code", "good refresh token"):
            value = outcome(r["expect"], rf"(getToken|get_token|createToken), {good}")["value"]
            assert "lab-" in (value.get("access_token") or value["accessToken"]), (r["id"], good)
        for bad in ("unknown code", "unknown refresh token"):
            e = outcome(r["expect"], rf"(getToken|get_token|createToken), {bad}")
            assert (e.get("code") or e.get("status")) == 400 and e["threw"], (r["id"], bad)
        if r["id"] != "node":      # Node's is listed for each version
            assert "threw" not in outcome(r["expect"], r"revoke_?[tT]oken")
        if r["id"] != "typescript":
            for old in ("", ", refresh"):
                e = outcome(r["expect"], rf"(tokensApi|tokens_api)\.create{old}, v1 gone \(404, JSON\)")
                assert e["threw"] == r["gone"].split(",")[0] and str(e.get("code") or e["status"]) in r["gone"], r["id"]


def test_other_pages_name_the_sdk_that_they_mean(site):
    """There are two sets of SDKs. "The Node SDK throws" and "the SDKs call v3" are true for the older set only."""
    pages, _ = site
    t = shown(pages[b.INTROSPECT])
    sdks = {s["id"]: s for s in FACTS["sdks"]}
    assert f'@hubspot/api-client {sdks["node"]["latest"]} for Node throws' in t and f'hubspot-api-client {sdks["ruby"]["latest"]} for Ruby returns nil' in t
    assert "@hubspot/sdk" in t
    v = shown(pages[b.VERSIONS])
    assert "older SDKs call it" in v and "new SDKs, still alpha versions, call it" in v
    assert "2026-03 loses its support in September 2027 too" in shown(pages[b.SDK])


def test_refresh_page_says_which_fields_the_sdks_sent(site):
    pages, _ = site
    assert "send the four fields that HubSpot's guide asks for" in shown(pages[b.REFRESH])
    for s in FACTS["sdks"]:
        cases = json.loads((ROOT / s["ran"]["expect"]).read_text())
        hits = [c["requests"] for name, c in cases.get("both", cases).items() if re.fullmatch(r"get_?[tT]oken, good refresh token", name)]
        assert len(hits) == 1 and len(hits[0]) == 1, s["id"]
        assert hits[0][0]["path"] == "/oauth/v3/token" and set(hits[0][0]["form"]) == {"grant_type", "refresh_token", "client_id", "client_secret"}, s["id"]


def test_new_sdks_are_named_as_alpha(site):
    pages, _ = site
    part = pages[b.SDK].split('id="dated"')[1].split("<h2")[0]
    assert "They are alpha versions" in part and "We read that in their code and did not run them" in part and len(FACTS["new_sdks"]["list"]) == 6
    assert "only read the other three" not in part
    for s in FACTS["new_sdks"]["list"]:
        assert f'href="{s["registry_url"]}"' in part and s["latest"] in part and re.search(r"alpha|a\d+$", s["latest"]), s["package"]
        assert re.fullmatch(r"\S+\.(js|py|php|rb|go|kt):\d+", s["file"]), s["file"]


def test_ruby_nil_and_the_made_up_refresh(site):
    pages, _ = site
    facts = (ROOT / "docs/facts.md").read_text()
    error = outcome("repro/sdk/ruby/expect.json", r"introspect_token\(\.\.\.\)\.active.*")
    assert f'{error["threw"]}: {error["message"]}' in shown(pages[b.SDK])
    assert outcome("repro/sdk/ruby/expect.json", "get_token, answer without token_use") == {"returned": "nil"}
    assert "Authorization: Bearer not-used" in facts
    t = shown(pages[b.REFRESH])
    for path in ("/oauth/v1/token", "/oauth/v3/token", "/oauth/2026-03/token", "/oauth/2026-09/token"):
        assert path in t.split("made-up refresh token")[1] and f"| `POST {path}` (02:1" in facts, path
    assert "BAD_REFRESH_TOKEN" in facts and "missing or invalid refresh token" in t and "missing or invalid refresh token" in facts
    assert f'href="../{b.SDK}#ran"' in pages[b.REFRESH] and f'href="../{b.SDK}#ran"' in pages[b.INTROSPECT]


def test_key_facts_of_the_other_question_pages(site):
    pages, _ = site
    facts = (ROOT / "docs/facts.md").read_text()
    t = shown(pages[b.REFRESH])
    assert "HubSpot does not say it in plain words" in t and "These are its tests, not ours" in t and "grant_type=refresh_token" in t
    t = shown(pages[b.INTROSPECT])
    for field in ("client_id", "client_secret", "token_type_hint", "user_id", "hub_id", "hub_domain"):
        assert field in t and f"`{field}`" in facts, field
    assert b.MISSING in t and b.MISSING in facts and '{"active":false}' in t and '{"active":false}' in facts
    for run in re.findall(r"actions/runs/(\d+)", pages[b.INTROSPECT]):
        assert any(run in (ROOT / f"repro/{w}/README.md").read_text() for w in ("js", "py")), run
    assert len(set(re.findall(r"actions/runs/(\d+)", pages[b.INTROSPECT]))) == 3
    t = shown(pages[b.VERSIONS])
    for v in ("/oauth/v3/", "/oauth/2026-03/", "/oauth/2026-09/"):
        assert v in t and v in facts, v
    assert "Unsupported from March 2028" in t and "We found no date on which v3 OAuth calls stop" in t


def test_better_auth_pages_link_their_own_run(site):
    pages, _ = site
    run = re.search(r"actions/runs/(\d+)", (ROOT / "repro/js/README.md").read_text().split("## Better Auth")[1])[1]
    for p in (b.E_BA_CODE, b.E_BA_USER, b.FIX, ""):
        assert f"actions/runs/{run}" in pages[p], p
    assert "Better Auth uses invalid_code for a token request that fails, whatever the reason" in shown(pages[b.E_BA_CODE])
    assert "In our run no user, account or session was saved" in shown(pages[b.E_BA_USER])


def test_pkce_sentence_names_the_reference(site):
    pages, _ = site
    for p in (b.FIX, ""):
        assert b.link(b.REF_TOKEN, "2026-03 token reference") in pages[p], p
        assert "do not list that field" not in shown(pages[p]), p
    assert "try one real sign-in" in shown(pages[b.FIX])


def test_failed_new_sdks_say_what_the_runs_showed(site):
    """Python, PHP and Ruby: their own methods fail with good values too, and a form that we make ourselves works."""
    pages, _ = site
    part = pages[b.SDK].split('id="dated"')[1].split("<h2")[0]
    rows = part.split('id="alphas"')[1].split("<tbody>")[1].split("</table>")[0].split("</tr>")[:-1]
    failed = FACTS["new_sdks"]["failed"]
    assert [f["id"] for f in failed] == ["python", "php", "ruby"] and len(rows) == 3
    readme = (ROOT / "repro/sdk/README.md").read_text()
    listed = {s["name"].lower(): s for s in FACTS["new_sdks"]["list"]}
    for f, row in zip(failed, rows):
        assert f["version"] == listed[f["id"]]["latest"] and f["version"] in row and f["version"] in readme, f["id"]
        assert f'actions/runs/{f["run"]}' in row and f["run"] in readme, f["id"]
        for word in ("sends", "error", "status", "own_form", "means"):
            assert b.esc(f[word]) in row, (f["id"], word)
        cases = json.loads((ROOT / f["expect"]).read_text())
        own = {n: c for n, c in cases.items() if re.match(r"(introspect|create)_?[tT]oken", n)}
        assert len(own) == 9, f["id"]
        for name, c in own.items():
            assert c["result"]["threw"] == f["error"], (f["id"], name)
            status = c["result"].get("status")
            assert f["status"] == (f"status {status}" if status else "no request, so no status"), (f["id"], name)
            if f["id"] == "python":
                assert c["requests"][0]["type"] == "application/json" and c["requests"][0]["body"] and "form" not in c["requests"][0]
            elif f["id"] == "php":
                assert c["requests"][0]["form"] == {}
            else:
                assert c["requests"] == [] and (name.endswith("no client secret") or "lab-client-secret" in c["result"]["message"])
        # with our own form: tokens for a good code and a good refresh token, false for the inactive one
        for good in ("good code", "good refresh token"):
            assert outcome(f["expect"], f"our form, token, {good}")["value"]["access_token"].startswith("lab-"), f["id"]
        got = outcome(f["expect"], r'our form, lookup, \{"active":false\}')
        assert got["value"] == {"active": False}
        assert got["returned"] == {"python": "PublicAccessTokenInfoResponse", "php": "array", "ruby": "Hash"}[f["id"]]
    assert outcome("repro/sdk/ruby-alpha/expect.json", r'our form, lookup, \{"active":false\}, then \.active')["threw"] == "NoMethodError"
    facts = (ROOT / "docs/facts.md").read_text()
    assert "status 415 for JSON, status 400 for an empty form" in part and facts.count("| **415** |") == 2 and "Unsupported Media Type" in facts and "BAD_GRANT_TYPE" in facts
    # the revocation: Ruby stops too; the stand-in accepts what Python and PHP send, so the page may not say that it works
    revoke = {f["id"]: outcome(f["expect"], r"revoke_?[tT]oken") for f in failed}
    assert revoke["ruby"]["threw"] == "NoMatchingPatternError" and "threw" not in revoke["python"] and "threw" not in revoke["php"]
    assert "Ruby stops there with the same error. Python and PHP gave no error" in part and "on the same registries" not in part
    assert "#send-the-form-yourself" in part and "### Send the form yourself" in readme


def test_pages_warn_about_the_new_sdks_that_fail(site):
    pages, _ = site
    sdk = flat(shown(pages[b.SDK]))
    assert "still alpha versions, are not a way out yet: they could not get or refresh a token in our run" in sdk
    assert "The new ones for Python, PHP and Ruby are no choice for the login yet, unless you send the form yourself" in sdk
    assert "Use the new SDK for TypeScript and JavaScript" in sdk
    assert "which are alpha versions, the refresh failed" in flat(shown(pages[b.REFRESH]))
    lookup = flat(shown(pages[b.INTROSPECT]))
    assert "status 415, “Unsupported Media Type”" in lookup and "empty answer" not in lookup and "do not send the form, so their lookup fails for a good token too" in lookup
    assert "In our runs against a stand-in, the one for TypeScript got tokens there, and those for Python, PHP and Ruby did not" in flat(shown(pages[b.VERSIONS]))
