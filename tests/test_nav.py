"""The panel's own pages say where they belong in the menu.

Every page comes from the page registry. Each says its group and what it
needs, so the menu can be grouped, folded and trimmed to what the device can
use without a second list to keep in step.
"""
import json
from pathlib import Path

from ovos_webui import pages
from ovos_webui.service import STATIC_DIR

REG = pages.load()
#: the panel's own pages: what these rules are about. A test machine with skills
#: installed also gets their settings pages (described.skill_page), which wear
#: the panel's skill icon and the Skill settings group
OWN = [p for p in REG.pages if p.builtin]


def _en():
    """The panel's English strings with every page's own, as served."""
    return REG.strings(
        "en", json.loads((Path(STATIC_DIR) / "i18n" / "en.json").read_text(encoding="utf-8")))


def test_the_panels_own_pages_all_load():
    assert REG.problems == []
    assert len(OWN) == len(pages.BUILTIN)
    assert all(p.package == pages.OWN_DIST for p in OWN)


def test_every_page_is_in_a_known_group():
    known = {g["id"] for g in pages.GROUPS}
    for page in OWN:
        assert page.group in known, page.id


def test_each_page_is_listed_once():
    paths = [p.path for p in REG.pages]
    assert len(paths) == len(set(paths))


def test_titles_and_group_names_match_the_english_locale():
    en = _en()
    for page in OWN:
        assert en.get(page.key) == page.label, page.id
    for group in pages.GROUPS:
        if group["level"] == "advanced":
            assert en.get(group["key"]) == group["label"], group["id"]


def test_every_page_has_its_own_icon():
    icons = [p.icon for p in OWN]
    assert all(icons), [p.id for p in OWN if not p.icon]
    assert len(set(icons)) == len(icons), "two pages share an icon"


def test_the_pages_a_bug_report_needs_are_everyday():
    everyday = {p.path for p in REG.pages if p.group == "everyday"}
    # About is where the versions are, and Setup is where a new device starts.
    assert {"/", "/setup", "/about", "/backup"} <= everyday


def test_managing_skills_sits_with_plugins():
    """Skills (install, remove, settings) is not one of the pages skills bring:
    it sits with Plugins under Advanced, first in Maintenance."""
    by_path = {p.path: p for p in REG.pages}
    assert by_path["/skills"].group == by_path["/plugins"].group == "maintenance"
    assert by_path["/skills"].order < by_path["/plugins"].order


def test_only_the_panel_s_pages_are_everyday_by_themselves():
    """Another package's page that names no group, or the everyday group,
    goes to More skills; the configuration can still move it."""
    groups = {g["id"]: g for g in pages.GROUPS}
    assert pages.DEFAULT_GROUP == "more" and groups["more"]["level"] == "everyday"
    assert all(p.builtin for p in REG.pages if p.group == "everyday")


def test_the_everyday_rows_for_skills():
    groups = {g["id"]: g for g in pages.GROUPS}
    for gid in ("games", "learning", "home", "screen"):
        assert groups[gid]["level"] == "everyday", gid
    order = [g["id"] for g in sorted(pages.GROUPS, key=lambda g: g["order"]) if g["level"] == "everyday"]
    assert order[0] == "everyday" and order[-1] == "more"


def test_the_core_pages_are_the_panels_own():
    assert pages.CORE <= {p.id for p in REG.pages}


def test_every_page_folder_is_one_of_the_panels_own():
    """The panel reads its own pages from BUILTIN, so a page folder left out
    of it would never show."""
    root = Path(pages.__file__).parent
    folders = {p.name for p in root.iterdir() if (p / "__init__.py").is_file()}
    assert folders == set(pages.BUILTIN)


def test_what_it_plays_for_you_is_in_the_library():
    groups = {g["id"]: g for g in pages.GROUPS}
    assert groups["library"]["level"] == groups["music"]["level"] == "everyday"
    assert groups["everyday"]["order"] < groups["library"]["order"] < groups["music"]["order"]


def test_every_group_but_the_everyday_pages_folds():
    js = (Path(STATIC_DIR) / "app.js").read_text(encoding="utf-8")
    assert 'groupRow(g, "nav-everyday")' in js, "the Library and Music fold like any group"
    assert 'foldRow(ADVANCED, "nav.advanced"' in js, "Advanced folds all its groups at once"
