"""The panel starts fast, asks PyPI little, and says whose recommendations
and store it shows."""
import io
import json
import urllib.error

from ovos_webui import capabilities, described, skillsio, updates
from ovos_webui.pages import _clashes


# ── starting ─────────────────────────────────────────────────────────────────
class _Dist:
    def __init__(self, texts):
        self.texts = texts

    def read_text(self, name):
        return self.texts.get(name)

    @property
    def files(self):  # the slow way: must not be used
        raise AssertionError("dist.files looks every file up on the disk")


def test_a_package_s_files_are_read_from_its_record():
    dist = _Dist({"RECORD": "ovos_skill_x/__init__.py,sha256=a,1\n"
                            "ovos_skill_x/controlpanel.json,sha256=b,2\n"
                            "ovos_skill_x-1.0.dist-info/RECORD,,\n"})
    assert "ovos_skill_x/controlpanel.json" in described._listed_files(dist)
    assert "ovos_skill_x" in described._tops(dist)


def test_an_egg_s_files_are_read_from_its_sources():
    dist = _Dist({"SOURCES.txt": "ovos_skill_y/controlpanel.json\n"})
    assert described._listed_files(dist) == ["ovos_skill_y/controlpanel.json"]


def test_route_clashes():
    shell = {("GET", "/api/about"), ("GET", "/api/skills/{skill_id}")}
    assert _clashes({("GET", "/api/about")}, shell, False) == {("GET", "/api/about")}
    # a page's {param} route would answer one of the shell's
    assert _clashes({("GET", "/api/{x}")}, shell, False) == {("GET", "/api/{x}")}
    # another method does not clash
    assert _clashes({("POST", "/api/about")}, shell, False) == set()
    # between pages it counts both ways
    assert _clashes({("GET", "/api/skills/x")}, shell, True) == {("GET", "/api/skills/x")}


# ── PyPI ─────────────────────────────────────────────────────────────────────
class _Answer(io.BytesIO):
    def __init__(self, body, etag):
        super().__init__(json.dumps(body).encode())
        self.headers = {"ETag": etag}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


SIMPLE = {"files": [{"filename": "ovos_skill_x-1.0.0-py3-none-any.whl"},
                    {"filename": "ovos_skill_x-1.1.0a2-py3-none-any.whl"},
                    {"filename": "ovos_skill_x-2.0.0.tar.gz", "yanked": True}]}


def test_the_newest_versions_come_from_the_simple_index(monkeypatch):
    asked = []

    def fake_open(url, headers=None):
        asked.append((url, headers))
        return _Answer(SIMPLE, '"e1"')

    monkeypatch.setattr("ovos_webui.pypi._open", fake_open)
    got = updates.latest_versions("ovos-skill-x")
    assert got == {"stable": "1.0.0", "alpha": "1.1.0a2", "etag": '"e1"'}, "a yanked release does not count"
    assert asked[0][0] == "https://pypi.org/simple/ovos-skill-x/"
    assert asked[0][1]["Accept"] == "application/vnd.pypi.simple.v1+json"


def test_an_unchanged_package_costs_pypi_an_empty_answer(monkeypatch):
    def not_modified(url, headers=None):
        assert headers.get("If-None-Match") == '"e1"'
        raise urllib.error.HTTPError(url, 304, "Not Modified", {}, None)

    monkeypatch.setattr("ovos_webui.pypi._open", not_modified)
    assert updates.latest_versions("ovos-skill-x", '"e1"') is None


def test_the_check_keeps_the_answer_pypi_says_is_unchanged(monkeypatch, tmp_path):
    cache = {"ovos-skill-x": {"fetched": 0, "stable": "1.0.0", "alpha": "1.1.0a2", "etag": '"e1"'}}
    written = {}
    monkeypatch.setattr(updates, "_read_cache", lambda: dict(cache))
    monkeypatch.setattr(updates, "_write_cache", lambda data: written.update(data))
    monkeypatch.setattr("ovos_webui.pypi.installed_versions", lambda: {"ovos-skill-x": "1.0.0"})
    monkeypatch.setattr(updates, "latest_versions", lambda name, etag=None: None)
    monkeypatch.setattr(updates, "release_channel", lambda: "alpha")
    got = updates.check_updates()
    assert got["packages"][0]["latest"] == "1.1.0a2" and got["outdated"] == 1
    assert written["ovos-skill-x"]["fetched"] > 0 and written["ovos-skill-x"]["etag"] == '"e1"'


def test_a_page_about_skills_asks_about_skills_only(monkeypatch):
    asked = []
    monkeypatch.setattr(updates, "_read_cache", lambda: {})
    monkeypatch.setattr(updates, "_write_cache", lambda data: None)
    monkeypatch.setattr("ovos_webui.pypi.installed_versions",
                        lambda: {"ovos-skill-x": "1.0", "ovos-tts-plugin-y": "1.0"})
    monkeypatch.setattr(updates, "latest_versions",
                        lambda name, etag=None: asked.append(name) or {"stable": "1.0", "alpha": "1.0"})
    got = updates.check_updates(kind="skill")
    assert asked == ["ovos-skill-x"] and [p["name"] for p in got["packages"]] == ["ovos-skill-x"]


def test_the_updates_route_refuses_a_strange_kind(client):
    assert client.get("/api/updates?kind=../x").status_code == 400


# ── whose recommendations ────────────────────────────────────────────────────
def test_a_distribution_s_recommendations_say_whose(client, monkeypatch):
    from ovos_webui import branding, recommends
    monkeypatch.setattr(recommends, "for_language",
                        lambda lang: {"available": True, "lang": lang, "profiles": {}, "from": "distribution"})
    monkeypatch.setattr(branding, "read", lambda raw=None: {"name": "Mydistro"})
    assert client.get("/api/plugins/recommended?lang=en-us").json()["by"] == "Mydistro"
    monkeypatch.setattr(recommends, "for_language",
                        lambda lang: {"available": True, "lang": lang, "profiles": {}, "from": "openvoiceos"})
    assert client.get("/api/plugins/recommended?lang=en-us").json()["by"] is None


# ── a skill that moved ───────────────────────────────────────────────────────
def test_a_moved_skill_s_old_settings_are_not_a_second_skill(monkeypatch):
    monkeypatch.setattr(skillsio, "list_skills", lambda: [
        {"skill_id": "ovos-skill-calc.olduser", "loaded": False},
        {"skill_id": "ovos-skill-calc.newuser", "loaded": True},
        {"skill_id": "ovos-skill-gone.someone", "loaded": False},
    ])
    monkeypatch.setattr(capabilities, "_summaries", lambda: {"ovos-skill-calc": "Sums"})
    ids = [s["id"] for s in capabilities.list_capabilities()["skills"]]
    assert "ovos-skill-calc.newuser" in ids and "ovos-skill-calc.olduser" not in ids
    # a skill with no installed one beside it is still listed, as before
    assert "ovos-skill-gone.someone" in ids
