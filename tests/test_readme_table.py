"""The README table says the same as data/projects.json."""
import copy
import importlib.util
import json
import re
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("readme_table", ROOT / "tools/readme_table.py")
rt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rt)
DATA = json.loads((ROOT / "data/projects.json").read_text(encoding="utf-8"))
README = (ROOT / "README.md").read_text(encoding="utf-8")


def check_counts(readme: str, rows: list) -> None:
    part = readme.split(rt.START)[1].split(rt.END)[0]
    want = Counter(p["status"] for p in rows)
    table = [line for line in part.splitlines() if line.startswith("| [")]
    assert len(table) == len(rows)
    assert f"the code of {len(rows)} projects" in part
    for status, label in rt.STATUS.items():
        assert sum(f"| {label} |" in line for line in table) == want[status], status
        said = re.search(rf"\b{label.lower()} (\d+)", part.split("This is not a complete list")[0])
        assert (int(said[1]) if said else 0) == want[status], status


def test_counts_match():
    check_counts(README, DATA["projects"])


def test_the_count_check_can_fail():
    with pytest.raises(AssertionError):
        check_counts(README, DATA["projects"][1:])


def test_readme_is_up_to_date():
    assert rt.render(README, DATA) == README


def test_every_project_is_complete():
    ids = [p["id"] for p in DATA["projects"]]
    assert len(ids) == len(set(ids))
    for p in DATA["projects"]:
        assert p["status"] in rt.STATUS and p["kind"] in rt.KIND and p["files"] and p["note"], p["id"]
        v1 = any("/oauth/v1/" in f["url_called"] for f in p["files"])
        assert v1 == (p["status"] in ("calls-v1", "not-affected")), p["id"]
        assert all(f["line"] > 0 and f["sha"] for f in p["files"]), p["id"]


def check_releases(rows: list) -> None:
    """Every entry has a release we read, or says that there is none, and not both."""
    for p in rows:
        assert bool(p["published"]) != p.get("no_release", False), p["id"]
        for x in p["published"]:
            assert x["registry"] and x["package"] and x["version"] and isinstance(x["ships_v1"], bool), p["id"]


def test_every_project_has_a_release_answer():
    check_releases(DATA["projects"])
    part = README.split(rt.START)[1].split(rt.END)[0]
    assert "| not checked |" not in part
    assert part.count("| no release |") == sum(p.get("no_release", False) for p in DATA["projects"])


def test_the_release_check_can_fail():
    rows = copy.deepcopy(DATA["projects"])
    next(p for p in rows if p["published"])["published"] = []
    with pytest.raises(AssertionError):
        check_releases(rows)


def test_no_issue_links_in_the_readme():
    """Links to other projects' issues stay in data/."""
    assert not re.search(r"github\.com/(?!Smith-synapsis-ai)[^/\s)]+/[^/\s)]+/(issues|pull)/\d+", README)


def test_a_new_status_changes_the_section():
    other = copy.deepcopy(DATA)
    other["projects"][0]["status"] = "unclear"
    assert rt.section(other) != rt.section(DATA)
