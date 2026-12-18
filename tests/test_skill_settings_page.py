"""A skill that describes its settings in settingsmeta, and has no page of
its own, gets a described settings page from the panel."""
import json
from types import SimpleNamespace as NS

import pytest

from ovos_webui import described, skillsio
from ovos_webui import pages

META = {"skillMetadata": {"sections": [
    {"name": "Radio", "fields": [
        {"name": "station", "type": "text", "label": "Station", "value": "DR P1"},
        {"name": "quality", "type": "select", "label": "Quality", "options": "Low|128;High|320", "value": "320"},
        {"name": "note", "type": "label", "label": "Some stations need an account."},
        {"name": "password", "type": "password", "label": "Password"},
    ]},
    {"name": "Other", "fields": [
        {"name": "useCelsius", "type": "checkbox", "label": "Celsius"},
        {"name": "loud", "type": "checkbox", "label": "Loud", "value": False},
    ]},
]}}


def _dist(*names):
    return NS(entry_points=[NS(group="opm.skill", name=n) for n in names])


@pytest.fixture
def skill(tmp_path, monkeypatch):
    pkg = tmp_path / "pkg"
    (pkg / "locale" / "da-DK").mkdir(parents=True)
    (pkg / "settingsmeta.json").write_text(json.dumps(META), encoding="utf-8")
    (pkg / "locale" / "da-DK" / "controlpanel.json").write_text(json.dumps({
        "settings.station": "Radiostation", "settings.station.hint": "Som stationen selv kalder sig",
        "settings.quality.option.320": "Høj", "settings.section.Radio": "Radio (da)"}), encoding="utf-8")
    monkeypatch.setattr(described, "_package_dir", lambda top: pkg if top == "ovos_skill_radio" else None)
    monkeypatch.setattr(skillsio, "skills_root", lambda: tmp_path / "skills")
    monkeypatch.setattr(pages, "_own_skill_id", lambda package: "radio.andlo")
    return pkg


def test_a_skill_with_settingsmeta_gets_a_settings_page(skill):
    found = described.skill_page("ovos-skill-radio", "1.0", ["ovos_skill_radio"], _dist("radio.andlo"))
    assert found.by_panel and found.data["id"] == "skill-radio"
    page, _ = pages.parse_described(found, "ovos-skill-radio", "1.0")
    assert page.group == "skill-settings" and page.by_panel
    blocks = page.described["blocks"]
    assert [b["type"] for b in blocks] == ["text", "form", "text", "form", "form", "text"]
    first = blocks[1]
    assert first["settings"] == "radio.andlo"
    assert [f["name"] for f in first["fields"]] == ["station", "quality"]
    assert first["fields"][0]["default"] == "DR P1"
    assert [o["value"] for o in first["fields"][1]["options"]] == ["128", "320"]
    # a name the format cannot carry stays on the Skills page, and the page says so
    assert [f["name"] for f in blocks[4]["fields"]] == ["loud"]
    assert blocks[-1]["text"]["key"] == "skill.settings.more"


def test_the_skills_own_words_under_the_pages_keys(skill):
    found = described.skill_page("ovos-skill-radio", "1.0", ["ovos_skill_radio"], _dist("radio.andlo"))
    da = found.strings["da"]
    station = found.data["blocks"][1]["fields"][0]
    assert da[station["label"]["key"]] == "Radiostation"
    assert da[station["hint"]] == "Som stationen selv kalder sig"
    quality = found.data["blocks"][1]["fields"][1]
    assert da[quality["options"][1]["label"]["key"]] == "Høj"
    assert da[found.data["blocks"][1]["heading"]["key"]] == "Radio (da)"
    # never the skill's own keys, which another skill could share
    assert not any(k.startswith("settings.") for t in found.strings.values() for k in t)
    assert found.strings["en"]["skill.settings.intro"]


def test_no_page_without_settingsmeta_or_with_more_than_one_skill(skill, tmp_path):
    assert described.skill_page("ovos-skill-radio", "1.0", ["ovos_skill_radio"], _dist("a.b", "c.d")) is None
    assert described.skill_page("ovos-skill-radio", "1.0", ["ovos_skill_radio"], _dist()) is None
    (skill / "settingsmeta.json").unlink()
    assert described.skill_page("ovos-skill-radio", "1.0", ["ovos_skill_radio"], _dist("radio.andlo")) is None


def test_the_settings_folder_wins_and_yaml_is_read(skill, tmp_path):
    folder = tmp_path / "skills" / "radio.andlo"
    folder.mkdir(parents=True)
    (folder / "settingsmeta.yaml").write_text(
        "skillMetadata:\n  sections:\n    - name: Mine\n      fields:\n        - name: city\n          type: text\n"
        "          label: City\n", encoding="utf-8")
    found = described.skill_page("ovos-skill-radio", "1.0", ["ovos_skill_radio"], _dist("radio.andlo"))
    assert [f["name"] for f in found.data["blocks"][1]["fields"]] == ["city"]
