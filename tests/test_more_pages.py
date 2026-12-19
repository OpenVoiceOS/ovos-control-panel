"""A package with more than one page: "pages" in its controlpanel.json names
the other files beside it, each a page of its own (docs/controlpanel-json.md)."""
import json

from ovos_webui import configio, described, pages


def page(pid, **more):
    return {"controlpanel": 1, "id": pid, "title": {"key": f"{pid}.title", "en": pid.title()},
            "bus": f"ovos.{pid.replace('-', '_')}.", "blocks": [{"type": "text", "text": {"key": f"{pid}.intro", "en": "Hi"}}],
            **more}


def install(tmp_path, monkeypatch, first, files=None, name="mydistro-house", top="mydistro_house"):
    (tmp_path / top).mkdir()
    (tmp_path / top / "__init__.py").write_text("")
    (tmp_path / top / "controlpanel.json").write_text(json.dumps(first))
    for fname, data in (files or {}).items():
        (tmp_path / top / fname).write_text(data if isinstance(data, str) else json.dumps(data))
    info = tmp_path / f"{name.replace('-', '_')}-1.0.dist-info"
    info.mkdir()
    (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {name}\nVersion: 1.0\n")
    (info / "top_level.txt").write_text(top + "\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    configio.user_config_path().write_text(json.dumps({"webui": {"pages": {"packages": [name]}}}))


def mine():
    return [f for f in described.discover() if f.package == "mydistro-house"]


def test_the_other_pages_are_found_in_order(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, page("house", pages=["controlpanel-guardian.json", "controlpanel-speech.json"]),
            {"controlpanel-guardian.json": page("house-guardian"), "controlpanel-speech.json": page("house-speech")})
    found = mine()
    assert [f.data["id"] for f in found] == ["house", "house-guardian", "house-speech"]
    assert [f.file for f in found] == ["controlpanel.json", "controlpanel-guardian.json", "controlpanel-speech.json"]
    assert len({f.root for f in found}) == 1, "the same folder: the same locale/ and pictures"


def test_each_is_a_page_in_the_menu(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, page("house", pages=["controlpanel-guardian.json"]),
            {"controlpanel-guardian.json": page("house-guardian")})
    reg = pages.load(files=mine())
    assert {"house", "house-guardian"} <= {p.id for p in reg.pages}
    assert {p.package for p in reg.pages if p.id.startswith("house")} == {"mydistro-house"}


def test_a_name_that_is_not_one_of_its_pages_is_passed_by(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch,
            page("house", pages=["../evil.json", "other.json", "controlpanel-x.json", "controlpanel-x.json", 7]),
            {"controlpanel-x.json": page("house-x"), "other.json": page("house-other")})
    assert [f.data["id"] for f in mine()] == ["house", "house-x"]


def test_a_missing_or_broken_page_is_left_out_and_named(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, page("house", pages=["controlpanel-gone.json", "controlpanel-bad.json"]),
            {"controlpanel-bad.json": "{not json"})
    reg = pages.load(files=mine())
    assert "house" in {p.id for p in reg.pages}, "the first page stays"
    named = {p["page"] for p in reg.problems}
    assert "mydistro-house (controlpanel-gone.json)" in named
    assert "mydistro-house (controlpanel-bad.json)" in named


def test_only_controlpanel_json_names_pages(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, page("house", pages=["controlpanel-a.json"]),
            {"controlpanel-a.json": page("house-a", pages=["controlpanel-b.json"]),
             "controlpanel-b.json": page("house-b")})
    found = mine()
    assert [f.data["id"] if isinstance(f.data, dict) else "error" for f in found] == ["house", "error"]


def test_pages_that_is_not_a_list_adds_nothing(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, page("house", pages="controlpanel-a.json"),
            {"controlpanel-a.json": page("house-a")})
    assert [f.data["id"] for f in mine()] == ["house"]


def test_the_first_page_with_pages_still_checks(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, page("house", pages=["controlpanel-a.json"]), {"controlpanel-a.json": page("house-a")})
    reg = pages.load(files=mine())
    assert not [p for p in reg.problems if p.get("package") == "mydistro-house"]
