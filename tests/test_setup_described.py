"""Setup's own steps described (#373): a device's screen walks the same guide,
while the browser keeps the page as it was."""
import pytest

from ovos_webui import pages


def test_setup_is_described_and_keeps_its_page():
    reg = pages.load()
    setup = {p.id: p for p in reg.pages}["setup"]
    assert setup.described and "setup-token-save" in setup.html
    heads = [(b.get("heading") or {}).get("key") for b in setup.described["blocks"]]
    assert "setup.d.language" in heads and "setup.d.wake" in heads


def test_the_language_step_offers_the_current_language_too(monkeypatch):
    from ovos_webui import configio
    from ovos_webui.pages.setup import answers
    monkeypatch.setattr(configio, "read_merged_config", lambda: {"lang": "fo-fo", "webui": {"access_token": "x"}})
    got = answers.get({})
    assert got["lang"] == "fo-fo" and got["langs"][0]["value"] == "fo-fo" and got["has_token"]
    saved = []
    monkeypatch.setattr(configio, "apply_quick_form", lambda values, bus=None: saved.append(values))
    answers.language({"lang": "da-DK"})
    assert saved == [{"lang": "da-dk"}]
    with pytest.raises(ValueError):
        answers.language({"lang": ""})


def test_the_wake_step_says_when_it_was_heard(monkeypatch):
    from ovos_webui.events import LOG_SINGLETON
    from ovos_webui.pages.setup import answers
    monkeypatch.setattr(LOG_SINGLETON, "_events", [])
    assert answers.wake({})["not_heard"]
    LOG_SINGLETON.add("wakeword", "hey mycroft")
    got = answers.wake({})
    assert got["heard"] and got["word"] == "hey mycroft" and got["recent"]
