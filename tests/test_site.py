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
    seen = 0
    for p, text in pages.items():
        lines = exact_texts(text)
        if p in b.ERROR_PAGES:
            assert lines, p
        which = "py" if p in (b.E_ALLAUTH, b.E_SOCIAL, b.E_SETTING) else "js"
        for line in lines:
            # a page of the site can start with a heading that the README puts in the same sentence, so each line is looked up alone
            assert line in readmes[which], (p, line)
            seen += 1
    assert seen >= 15


def test_titles_and_links_of_error_texts(site):
    """The error texts in titles and in the list on the home page, which have no mark."""
    pages, _ = site
    want = {b.E_AUTHJS: ("error=Configuration", '"response" is not a conform Token Endpoint response'), b.E_NEXT: ("OAUTH_CALLBACK_ERROR", "expected 200 OK, got: 404 Not Found"),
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
    assert len(pages) == 8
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
        name = re.search(re.escape(b.METER) + r"([a-z]+)\.css", text)[1]
        assert (ROOT / "meter" / f"{name}.css").exists()


def test_result_tables_have_every_row_of_the_readmes(site):
    pages, _ = site
    home = pages[""]
    for w in ("js", "py"):
        run = re.search(r"actions/runs/(\d+)", (ROOT / f"repro/{w}/README.md").read_text())[1]
        assert run in home
        for t in b.tables((ROOT / f"repro/{w}/README.md").read_text()):
            if t[0][0] in ("v1 answers", "Stand-in", "Library"):
                for row in t[1:]:
                    cells = [html.unescape(re.sub(r"<[^>]+>", "", b.md(c, f"repro/{w}"))) for c in row]
                    assert "".join(cells) in shown(home), row
    assert "**" not in shown(home)


def test_diffs_and_override_are_the_files_that_ran(site):
    pages, _ = site
    text = shown(pages[b.FIX])
    for f in ("repro/js/variants/options-override.mjs", "repro/js/patch/auth-core-0.41.3.diff", "repro/js/patch/next-auth-4.24.15.diff", "repro/py/patch/django-allauth-65.23.3.diff", "repro/py/patch/social-auth-core-7.4.0.diff"):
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
    assert part.count("We ran it: the fix") == 4
