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
    assert "did not run" in t and "/oauth/v3/" in t and "A contributor to the PHP SDK wrote" in t
    readme = (ROOT / "repro/sdk/README.md").read_text()      # the run of the Node client: same run, same error text
    assert b.SDK_RUN in text and b.SDK_RUN in readme
    assert "TypeError: typeMap[type].getAttributeTypeMap is not a function" in t and "TypeError: typeMap[type].getAttributeTypeMap is not a function" in readme
    assert "token_use" in t and "try one real sign-in" in t
    assert t.count("getToken(") == 2 and "tokensApi.create(" in t and "advanced_api.get_token(" in t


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
