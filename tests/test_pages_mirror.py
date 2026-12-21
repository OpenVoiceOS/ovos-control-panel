"""webui.pages.mirror: the pages of packages installed where the assistant runs, when the panel runs elsewhere."""
import json
import sys
import time

import pytest
from fastapi.testclient import TestClient

from ovos_webui import configio, mirror
from ovos_webui.service import create_app

PAGE = {
    "controlpanel": 1, "id": "buttons", "title": {"key": "buttons.title", "en": "Buttons"},
    "group": "home", "bus": "ovos.buttons.",
    "blocks": [{"type": "status", "query": "ovos.buttons.status", "rows": [{"label": "buttons.rooms", "value": "{rooms}"}]}],
}
PACKAGE = "ovos-skill-buttons"
SKILL_ID = "ovos-skill-buttons.someone"


def fake_wheel(where, name=PACKAGE, version="0.1.0", page=PAGE, skill_id=SKILL_ID):
    """What `pip install --no-deps --target` leaves: the package, with its controlpanel.json, and its dist-info."""
    module = name.replace("-", "_")
    pkg = where / module
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "__init__.py").write_text("raise ImportError('nothing here is run')\n")
    (pkg / "controlpanel.json").write_text(json.dumps(page))
    info = where / f"{module}-{version}.dist-info"
    info.mkdir(exist_ok=True)
    (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n")
    (info / "top_level.txt").write_text(module + "\n")
    (info / "entry_points.txt").write_text(f"[opm.skill]\n{skill_id} = {module}:Skill\n")
    files = [f"{module}/__init__.py", f"{module}/controlpanel.json",
             f"{info.name}/METADATA", f"{info.name}/top_level.txt", f"{info.name}/entry_points.txt", f"{info.name}/RECORD"]
    (info / "RECORD").write_text("".join(f"{f},,\n" for f in files))


@pytest.fixture
def folder(tmp_path, monkeypatch):
    """The copy turned on, apart from the assistant, in a folder of the test's own; pip copies fake wheels."""
    where = tmp_path / "pages"
    monkeypatch.setattr(mirror, "folder", lambda: where)
    monkeypatch.setattr(mirror, "wanted", lambda: True)
    monkeypatch.setattr("ovos_webui.pages.colocated", lambda have=None: False)
    monkeypatch.setattr(mirror, "_spec", lambda name: name)
    runs = []

    def pip(specs, target):
        runs.append(list(specs))
        for spec in specs:
            if spec.startswith("ovos-skill-broken"):
                return False
            fake_wheel(target, name=spec.split("==")[0])
        return True
    monkeypatch.setattr(mirror, "_pip", pip)
    _write_skills_list([])
    yield where, runs
    if str(where) in sys.path:
        sys.path.remove(str(where))


def _write_skills_list(lines):
    from ovos_config.locations import get_xdg_config_save_path
    from pathlib import Path
    path = Path(get_xdg_config_save_path()) / "skills.list"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")


def _menu(c):
    html = c.get("/").text
    nav = json.loads(html.split('id="ovos-nav">', 1)[1].split("</script>", 1)[0])
    return {p["id"] for p in nav["pages"]}


def _settle(m):
    m.jobs.join()


# ── turned on or not ─────────────────────────────────────────────────────────
def test_off_unless_asked(monkeypatch):
    monkeypatch.setattr("ovos_webui.pages.colocated", lambda have=None: False)
    assert mirror.wanted() is False
    assert mirror.prepare() is None


def test_asked_in_the_configuration(monkeypatch):
    monkeypatch.setattr(configio, "section", lambda name: {"pages": {"mirror": True}} if name == "webui" else {})
    assert mirror.wanted() is True


def test_nothing_to_copy_next_to_the_assistant(monkeypatch):
    monkeypatch.setattr(mirror, "wanted", lambda: True)
    monkeypatch.setattr("ovos_webui.pages.colocated", lambda have=None: True)
    assert mirror.enabled() is False and mirror.prepare() is None


def test_prepare_puts_the_folder_last_on_the_path(folder):
    where, _ = folder
    assert mirror.prepare() == where
    assert sys.path[-1] == str(where) and where.is_dir()


# ── skills.list ──────────────────────────────────────────────────────────────
def test_skills_list_names_packages_only():
    _write_skills_list(["# a comment", "ovos-skill-one", "ovos-skill-two>=0.2  # pinned", "",
                        "git+https://github.com/someone/ovos-skill-three", "-r other.txt"])
    assert mirror.listed() == ["ovos-skill-one", "ovos-skill-two"]


def test_catch_up_copies_what_skills_list_names(folder):
    where, runs = folder
    mirror.prepare()
    _write_skills_list([PACKAGE, "ovos-skill-other"])
    assert sorted(mirror.catch_up(where)) == [PACKAGE, "ovos-skill-other"]
    assert set(mirror.copied(where)) == {PACKAGE, "ovos-skill-other"}
    runs.clear()
    assert mirror.catch_up(where) == [], "what is there already is not copied again"
    assert runs == []


def test_one_that_fails_leaves_the_rest(folder):
    where, runs = folder
    assert mirror.copy(["ovos-skill-broken", PACKAGE], where) == [PACKAGE]
    assert runs[0] == ["ovos-skill-broken", PACKAGE], "first all in one go"


def test_only_ovos_packages_and_none_the_panel_has(folder):
    where, runs = folder
    assert mirror.copy(["requests", "numpy"], where) == []
    assert mirror.copy(["fastapi"], where) == []
    assert runs == []


# ── taking out ───────────────────────────────────────────────────────────────
def test_remove_takes_the_files_and_the_dist_info(folder):
    where, _ = folder
    fake_wheel(where)
    assert mirror.remove(PACKAGE, where) is True
    assert mirror.copied(where) == {}
    assert list(where.iterdir()) == []


def test_remove_never_goes_outside_the_folder(folder, tmp_path):
    where, _ = folder
    fake_wheel(where)
    outside = tmp_path / "precious.txt"
    outside.write_text("keep me")
    info = next(where.glob("*.dist-info"))
    with (info / "RECORD").open("a") as f:
        f.write("../precious.txt,,\n")
    mirror.remove(PACKAGE, where)
    assert outside.read_text() == "keep me"


# ── following the installer on the bus ───────────────────────────────────────
def test_an_install_on_the_bus_is_copied_when_it_completes(folder, bus):
    where, _ = folder
    m = mirror.Mirror(bus, where).start(catch_up_first=False)
    bus.emit(_msg("ovos.pip.install", {"packages": [PACKAGE + ">=0.1"]}))
    _settle(m)
    assert mirror.copied(where) == {}, "not before ovos-core says it is done"
    bus.emit(_msg("ovos.pip.install.complete"))
    _settle(m)
    assert set(mirror.copied(where)) == {PACKAGE}


def test_a_failed_install_is_forgotten(folder, bus):
    where, _ = folder
    m = mirror.Mirror(bus, where).start(catch_up_first=False)
    bus.emit(_msg("ovos.skills.install", {"url": PACKAGE}))
    bus.emit(_msg("ovos.skills.install.failed", {"error": "pip error"}))
    bus.emit(_msg("ovos.pip.install.complete"))
    _settle(m)
    assert mirror.copied(where) == {}


def test_an_uninstall_by_skill_id_takes_the_copy_out(folder, bus):
    where, _ = folder
    fake_wheel(where)
    m = mirror.Mirror(bus, where).start(catch_up_first=False)
    bus.emit(_msg("ovos.skills.uninstall", {"skill": SKILL_ID}))
    bus.emit(_msg("ovos.skills.uninstall.complete"))
    _settle(m)
    assert mirror.copied(where) == {}


# ── in the panel ─────────────────────────────────────────────────────────────
def test_the_page_comes_and_goes_in_the_running_panel(folder, bus):
    where, _ = folder
    bus.on("ovos.buttons.status", lambda m: bus.emit(m.response({"rooms": 3})))
    app = create_app(bus=bus, host="0.0.0.0", token="s3cret-token", connect_bus=False)
    with TestClient(app, base_url="http://127.0.0.1:8500",
                    headers={"sec-fetch-site": "same-origin", "Authorization": "Bearer s3cret-token"}) as c:
        assert "buttons" not in _menu(c)
        bus.emit(_msg("ovos.pip.install", {"packages": [PACKAGE]}))
        bus.emit(_msg("ovos.pip.install.complete"))
        _wait(lambda: PACKAGE in mirror.copied(where))
        _touch(where)
        assert "buttons" in _menu(c), "the assistant's skill has its page here, without a restart"
        assert c.post("/api/cp/buttons/query", json={"ref": "b0"}).json() == {"rooms": 3}
        bus.emit(_msg("ovos.pip.uninstall", {"packages": [PACKAGE]}))
        bus.emit(_msg("ovos.pip.uninstall.complete"))
        _wait(lambda: PACKAGE not in mirror.copied(where))
        _touch(where)
        assert "buttons" not in _menu(c)


def _msg(topic, data=None):
    from ovos_bus_client.message import Message
    return Message(topic, data or {})


def _wait(done, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        if done():
            return
        time.sleep(0.05)
    raise AssertionError("did not happen in time")


def _touch(where):
    """A folder's time has a coarse grain on some file systems; make sure the change shows."""
    import os
    st = where.stat()
    os.utime(where, ns=(st.st_atime_ns, st.st_mtime_ns + 10_000_000))
