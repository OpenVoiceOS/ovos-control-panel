"""A button whose answer is an address to open beside the panel ("open")."""
import pytest

from ovos_webui import described


def page(action):
    return {"controlpanel": 1, "id": "house", "title": "house.title", "bus": "ovos.house.",
            "blocks": [{"type": "actions", "actions": [action]}]}


def checked(action):
    data, _ = described.check(page(action), "mydistro-house")
    return data["blocks"][0]["actions"][0]


def test_open_names_a_field_of_the_answer():
    a = checked({"label": "house.login", "send": "ovos.house.login", "open": "login.url", "host": True})
    assert a["open"] == "login.url" and a["host"] is True


def test_without_open_nothing_is_opened():
    assert "open" not in checked({"label": "house.go", "send": "ovos.house.go"})


@pytest.mark.parametrize("bad", ["", "Url", "../x", "a b", 3, "a.b.c.d.e"])
def test_open_is_a_field_name(bad):
    with pytest.raises(described.DescribedError):
        checked({"label": "house.go", "send": "ovos.house.go", "open": bad})


def test_open_needs_an_answer():
    with pytest.raises(described.DescribedError):
        checked({"label": "house.go", "send": "ovos.house.go", "answer": False, "open": "url"})
