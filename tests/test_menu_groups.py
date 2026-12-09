"""The menu's groups for the pages skills bring, the favourites, and icons
that would show as a block or not at all."""
import json
import re

import pytest
from fastapi.testclient import TestClient

from ovos_webui import configio, described, pages, skillinfo
from ovos_webui.fsutils import atomic_write
from ovos_webui.service import create_app

LINE = (b"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='#000'>"
        b"<path d='M4 4h16v16H4z'/></svg>")
BLOCK = (b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><rect width="512" height="512" '
         b'rx="96" fill="#3B1F4A"/><path fill="#fff" d="M100 100h300v300H100z"/></svg>')


def _page(pid, **extra):
    return dict({"controlpanel": 1, "id": pid, "title": {"key": f"{pid}.title", "en": pid.title()},
                 "bus": f"ovos.{pid}.", "blocks": [{"type": "text", "text": {"key": f"{pid}.t", "en": "Hi"}}]},
                **extra)


def _found(tmp_path, pid, icon=None, **extra):
    root = tmp_path / f"ovos_skill_{pid}"
    root.mkdir()
    data = _page(pid, **extra)
    if icon is not None:
        (root / "controlpanel.svg").write_bytes(icon)
        data["icon"] = "controlpanel.svg"
    return described.Found(f"ovos-skill-{pid}", "1.0", f"ovos_skill_{pid}", root, data)


# ── where a skill's page goes ────────────────────────────────────────────────
def test_a_page_that_names_no_group_goes_to_more_skills(tmp_path):
    reg = pages.load(eps=[], files=[_found(tmp_path, "quiet")])
    assert reg.by_id()["quiet"].group == "more"


def test_a_page_that_asks_for_everyday_goes_to_more_skills(tmp_path):
    reg = pages.load(eps=[], files=[_found(tmp_path, "pushy", group="everyday")])
    assert reg.by_id()["pushy"].group == "more"


def test_the_configuration_can_still_put_a_page_in_everyday(tmp_path):
    reg = pages.load(eps=[], files=[_found(tmp_path, "house", group="games")])
    nav = reg.nav(pages.prefs({"pages": {"move": {"house": {"group": "everyday"}}}}))
    assert [p for p in nav["pages"] if p["id"] == "house"][0]["group"] == "everyday"


def test_a_skill_picks_one_of_the_everyday_rows(tmp_path):
    reg = pages.load(eps=[], files=[_found(tmp_path, f"g{gid}", group=gid)
                                    for gid in ("games", "learning", "home", "screen")])
    assert {p.group for p in reg.pages} == {"games", "learning", "home", "screen"}
    assert not reg.problems


def test_pages_at_the_same_place_read_a_to_z(tmp_path):
    files = [_found(tmp_path, name, group="games") for name in ("yatzy", "chess", "ludo")]
    reg = pages.load(eps=[], files=files)
    assert [p.id for p in reg.pages] == ["chess", "ludo", "yatzy"]


# ── icons ────────────────────────────────────────────────────────────────────
def test_an_app_icon_with_its_own_background_fills_its_square():
    assert described.fills_its_square(BLOCK)
    assert not described.fills_its_square(LINE)
    # a background that is not drawn does not count
    assert not described.fills_its_square(BLOCK.replace(b'fill="#3B1F4A"', b'fill="none"'))
    # nor does a small square inside the picture
    assert not described.fills_its_square(BLOCK.replace(b'width="512" height="512"',
                                                        b'x="100" y="100" width="40" height="40"'))


@pytest.mark.parametrize("icon", [BLOCK, b"\xb2\xf81\x9aY\xec"])
def test_a_bad_icon_costs_the_page_its_icon_not_its_place(tmp_path, icon):
    reg = pages.load(eps=[], files=[_found(tmp_path, "teacher", icon=icon, group="learning")])
    page = reg.by_id()["teacher"]
    assert page.icon is None
    # the menu shows the panel's own icon for the kind of package instead
    assert page.nav()["icon"] == "/static/nav/page-skill.svg"


def test_a_good_icon_is_kept(tmp_path):
    reg = pages.load(eps=[], files=[_found(tmp_path, "fine", icon=LINE, group="games")])
    assert reg.by_id()["fine"].nav()["icon"].startswith("data:image/svg+xml;base64,")


# ── favourites ───────────────────────────────────────────────────────────────
def _menu(client, path="/about"):
    body = client.get(path).text
    return json.loads(re.search(r'id="ovos-nav">(.*?)</script>', body).group(1))


def test_the_starred_pages_come_with_the_menu(client):
    assert _menu(client)["pinned"] == []
    assert client.post("/api/pages/intents/pinned", json={"pinned": True}).status_code == 200
    assert client.post("/api/pages/backup/pinned", json={"pinned": True}).status_code == 200
    assert _menu(client)["pinned"] == ["intents", "backup"]
    assert configio.section("webui")["pages"]["pinned"] == ["intents", "backup"]
    client.post("/api/pages/intents/pinned", json={"pinned": False})
    assert _menu(client)["pinned"] == ["backup"]
    client.post("/api/pages/backup/pinned", json={"pinned": False})
    assert "pinned" not in (configio.section("webui").get("pages") or {})


def test_a_star_for_no_page_is_refused(client):
    assert client.post("/api/pages/nothing-here/pinned", json={"pinned": True}).status_code == 404


def test_a_starred_page_that_is_gone_is_left_out(client):
    atomic_write(configio.user_config_path(),
                 json.dumps({"webui": {"pages": {"pinned": ["gone", "about", 7], "disabled": []}}}))
    assert _menu(client)["pinned"] == ["about"]
    assert any("pinned" in x for x in client.get("/api/pages").json()["settings"])


# ── a skill's own icon on the Skills page ────────────────────────────────────
def test_the_svg_a_skill_ships_is_an_icon():
    assert skillinfo._sniff(LINE) == "image/svg+xml"
    assert skillinfo._sniff(b'<?xml version="1.0"?>\n' + LINE) == "image/svg+xml"
    assert skillinfo._sniff(LINE.replace(b"</svg>", b"<script>alert(1)</script></svg>")) is None


def test_an_installed_skill_shows_the_icon_it_ships(monkeypatch, tmp_path):
    pkg = tmp_path / "ovos_skill_local"
    (pkg / "locale" / "en-us").mkdir(parents=True)
    (pkg / "icon.png").write_bytes(b"\x89PNG\r\n\x1a\nlocal")

    class Dist:
        files = ["ovos_skill_local/locale/en-us/skill.json", "ovos_skill_local/icon.png"]

        def locate_file(self, rel):
            return tmp_path / rel

    monkeypatch.setattr(skillinfo, "_installed", lambda name: Dist())
    got = skillinfo.local_icon("ovos-skill-local",
                               "https://raw.githubusercontent.com/x/ovos-skill-local/dev/icon.png")
    assert got == (b"\x89PNG\r\n\x1a\nlocal", "image/png")
    # a skill that is not installed has no local icon
    monkeypatch.setattr(skillinfo, "_installed", lambda name: None)
    assert skillinfo.local_icon("ovos-skill-local") is None


def test_the_icon_route_runs_nothing(bus, monkeypatch):
    monkeypatch.setattr(skillinfo, "icon", lambda package: (LINE, "image/svg+xml"))
    app = create_app(bus=bus, connect_bus=False)
    with TestClient(app, base_url="http://127.0.0.1", headers={"sec-fetch-site": "same-origin"}) as c:
        got = c.get("/api/skillinfo/ovos-skill-anything/icon")
    assert got.status_code == 200 and got.headers["content-type"].startswith("image/svg+xml")
    assert "sandbox" in got.headers["content-security-policy"]


# ── a form that adds something new ───────────────────────────────────────────
def test_a_send_form_with_nothing_to_read_starts_from_its_defaults():
    """A form that adds something new (a day plan, say) has nothing to read
    first: it sends, waits for the answer, and needs no query."""
    page = _page("plans", blocks=[{"type": "form", "save": {"send": "ovos.plans.save"},
                                   "fields": [{"name": "name", "label": "plans.name", "required": True}]}])
    out, refs = described.check(page, "ovos-skill-plans")
    form = out["blocks"][0]
    assert form["send"] == "ovos.plans.save" and "query" not in form and "answer" not in form
