"""Skills as a described page (#373): its answers, and a list's search box."""
import pytest

from ovos_webui import described


@pytest.fixture
def skills(monkeypatch):
    from ovos_webui import capabilities, configio
    from ovos_webui.pages.skills import answers
    monkeypatch.setattr(capabilities, "list_capabilities", lambda: {"skills": [
        {"id": "ovos-skill-a.x", "skill_id": "ovos-skill-a.x", "package": "ovos-skill-a", "name": "A", "description": "aa"},
        {"id": "ovos-skill-b", "skill_id": None, "package": "ovos-skill-b", "name": "B", "description": ""}]})
    monkeypatch.setattr(configio, "user_or_merged", lambda path: ["ovos-skill-a.x"])
    monkeypatch.setattr(answers, "_newer", lambda: {"ovos-skill-b": "2.0.0"})
    return answers


def test_the_installed_skills_say_on_or_off_and_a_newer_version(skills):
    rows = {r["id"]: r for r in skills.mine({})["skills"]}
    a, b = rows["ovos-skill-a.x"], rows["ovos-skill-b"]
    assert (a["enabled"], a["state"], a["switchable"]) == (False, "off", True)
    assert (b["enabled"], b["state"], b["latest"], b["switchable"]) == (True, "on_new", "2.0.0", False)


def test_update_and_remove_go_to_the_installer_with_the_skills_package(skills, monkeypatch):
    from ovos_webui import installer
    asked = []
    inst = installer.Installer()

    def fake(what):
        def go(package, bus=None):
            asked.append((what, package))
            j = installer.Job(what, package)
            return j
        return go
    monkeypatch.setattr(inst, "upgrade", fake("upgrade"))
    monkeypatch.setattr(inst, "uninstall", fake("uninstall"))
    monkeypatch.setattr(installer, "INSTALLER", inst)
    assert skills.update({"id": "ovos-skill-b"})["text"] == "job.upgrade.running"
    assert skills.remove({"id": "ovos-skill-a.x"})["state"] == "running"
    assert asked == [("upgrade", "ovos-skill-b"), ("uninstall", "ovos-skill-a")]
    with pytest.raises(ValueError):
        skills.remove({"id": "nothing-here"})


def test_find_more_searches_the_release_without_a_search_and_pypi_with_one(skills, monkeypatch):
    from ovos_webui import pypi
    seen = []

    def search(query="", kind="", only_release=False, limit=200, **_):
        seen.append((query, kind, only_release))
        return {"results": [{"name": "ovos-skill-c", "installed": False, "in_release": True},
                            {"name": "ovos-skill-a", "installed": True, "in_release": True}]}
    monkeypatch.setattr(pypi, "search", search)
    assert skills.find({})["results"] == [{"name": "ovos-skill-c", "where": "release"}]
    skills.find({"search": " jokes "})
    assert seen == [("", "skill", True), ("jokes", "skill", False)]


def test_a_list_search_is_checked_and_only_goes_to_its_own_list():
    page = {"controlpanel": 1, "id": "p", "bus": "ovos.p.", "blocks": [
        {"type": "list", "query": "ovos.p.list", "search": {"placeholder": {"key": "p.ph", "en": "Find"}}},
        {"type": "list", "query": "ovos.p.other"}]}
    out, refs = described.check(page, "ovos-skill-p")
    assert out["blocks"][0]["search"]["placeholder"]["key"] == "p.ph" and "search" not in out["blocks"][1]
    assert described.message_for(refs, "b0", {"params": {"search": "abc"}})[1] == {"search": "abc"}
    with pytest.raises(described.DescribedError):
        described.message_for(refs, "b1", {"params": {"search": "abc"}})
    with pytest.raises(described.DescribedError):
        described.message_for(refs, "b0", {"params": {"search": "x" * 101}})


def test_the_skills_page_is_described_and_all_about_skills_keeps_the_old_one():
    from ovos_webui import pages
    reg = pages.load()
    by = {p.id: p for p in reg.pages}
    assert by["skills"].described and "#skilllist" not in by["skills"].html
    assert "skilllist" in by["skills-all"].html and by["skills-all"].group == "maintenance"
