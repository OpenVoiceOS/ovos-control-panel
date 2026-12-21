"""A package installed or removed while the panel runs: its described pages come and go without a restart."""
import json

import pytest
from fastapi.testclient import TestClient

from ovos_webui import described, pages
from ovos_webui.service import create_app

DANCE = {
    "controlpanel": 1, "id": "dance", "title": {"key": "dance.title", "en": "Dance teacher"},
    "group": "learning", "bus": "ovos.dance.",
    "blocks": [{"type": "status", "query": "ovos.dance.status", "rows": [{"label": "dance.level", "value": "{level}"}]}],
}


def _found(tmp_path, page=DANCE, package="ovos-skill-dance-teacher", version="0.1.0"):
    root = tmp_path / package.replace("-", "_")
    root.mkdir(exist_ok=True)
    return described.Found(package, version, package.replace("-", "_"), root, json.loads(json.dumps(page)))


@pytest.fixture
def app(bus, monkeypatch, tmp_path):
    """The panel with no described page, and a way to install one: discover() answers what is "installed", and the
    mark of the installed packages changes as pip's would."""
    installed: list = []
    mark = [1]
    monkeypatch.setattr(described, "discover", lambda: list(installed))
    monkeypatch.setattr(pages, "installed_mark", lambda: (("site-packages", mark[0]),))

    def install(found):
        installed.append(found)
        mark[0] += 1

    def remove(package):
        installed[:] = [f for f in installed if f.package != package]
        mark[0] += 1

    bus.on("ovos.dance.status", lambda m: bus.emit(m.response({"level": "beginner"})))
    app = create_app(bus=bus, host="0.0.0.0", token="s3cret-token", connect_bus=False)
    with TestClient(app, base_url="http://127.0.0.1:8500",
                    headers={"sec-fetch-site": "same-origin", "Authorization": "Bearer s3cret-token"}) as c:
        yield c, install, remove


def _menu(c):
    html = c.get("/").text
    nav = json.loads(html.split('id="ovos-nav">', 1)[1].split("</script>", 1)[0])
    return {p["id"] for p in nav["pages"]}


def test_a_page_installed_since_comes_into_the_menu_and_answers(app, tmp_path):
    c, install, _ = app
    assert "dance" not in _menu(c)
    assert c.get("/api/cp/dance/page").status_code == 404
    install(_found(tmp_path))
    assert "dance" in _menu(c), "the menu has it without a restart"
    assert c.get("/api/cp/dance/page").json()["page"]["id"] == "dance"
    assert c.post("/api/cp/dance/query", json={"ref": "b0"}).json() == {"level": "beginner"}
    page = c.get("/dance")
    assert page.status_code == 200 and 'id="cp-desc"' in page.text, "its own address works too"
    assert any(p["id"] == "dance" for p in c.get("/api/pages").json()["pages"])


def test_a_page_whose_package_was_removed_goes(app, tmp_path):
    c, install, remove = app
    install(_found(tmp_path))
    assert "dance" in _menu(c)
    remove("ovos-skill-dance-teacher")
    assert "dance" not in _menu(c)
    assert c.get("/api/cp/dance/page").status_code == 404
    assert c.get("/dance").status_code == 404


def test_nothing_installed_reads_nothing_again(monkeypatch):
    reg = pages.load(eps=[], files=[])
    calls = []
    monkeypatch.setattr(pages, "load", lambda *a, **k: calls.append(1) or pages.Registry())
    assert reg.refresh_if_changed() is False
    assert calls == [], "the same mark: the pages are not read again"


def test_the_panels_own_and_python_pages_stay(tmp_path):
    reg = pages.load()
    own = [p.id for p in reg.pages if p.described is None]
    new = pages.load(files=[_found(tmp_path)])
    assert reg.refresh(new) is True
    assert [p.id for p in reg.pages if p.described is None] == own
    assert "dance" in reg.by_id()
    assert reg.refresh(new) is False, "the same pages again: no change"


def test_a_described_page_cannot_take_a_python_pages_place(tmp_path):
    reg = pages.load()
    taken = next(p for p in reg.pages if p.described is None)
    clash = dict(DANCE, id=taken.id)
    new = pages.load(eps=[], files=[_found(tmp_path, clash)])
    reg.refresh(new)
    assert reg.by_id()[taken.id] is taken


def test_the_mark_changes_when_a_package_folder_is_added(tmp_path, monkeypatch):
    import sys
    import time
    monkeypatch.setattr(sys, "path", [str(tmp_path)])
    before = pages.installed_mark()
    time.sleep(0.01)
    (tmp_path / "ovos_skill_dance_teacher-0.1.0.dist-info").mkdir()
    assert pages.installed_mark() != before
