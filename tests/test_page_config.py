"""webui.pages, webui.groups and webui.branding: what a distribution or the
user can change about the menu and the look, with configuration only."""
import json
import re

import pytest

from ovos_webui import branding, configio, pages
from ovos_webui.fsutils import atomic_write

REG = pages.load()


def _set_webui(webui):
    atomic_write(configio.user_config_path(), json.dumps({"webui": webui}))


def _menu(client, path="/about"):
    body = client.get(path).text
    return json.loads(re.search(r'id="ovos-nav">(.*?)</script>', body).group(1))


# ── webui.pages and webui.groups ──────────────────────────────────────────────
def test_prefs_reads_and_checks_the_settings():
    p = pages.prefs({
        "pages": {"disabled": ["personas", "about", 3], "move": {"translate": {"group": "screen", "order": 5}}},
        "groups": {"order": ["screen", "voice"], "rename": {"device": {"label": "Hardware"}, "x": {}}}})
    assert p.disabled == {"personas"}
    assert p.move == {"translate": {"group": "screen", "order": 5}}
    assert p.group_order == ["screen", "voice"]
    assert p.rename["device"]["label"] == "Hardware"
    assert any("core page" in x for x in p.problems)
    assert any("webui.groups.rename.x" in x for x in p.problems)


def test_nothing_set_means_the_menu_as_it_ships():
    assert REG.nav(pages.prefs({})) == REG.nav()


def test_the_menu_follows_the_settings():
    nav = REG.nav(pages.prefs({
        "pages": {"disabled": ["personas"], "move": {"translate": {"group": "device", "order": 5}}},
        "groups": {"order": ["device"], "rename": {"maintenance": {"label": "Upkeep"}}}}))
    ids = [p["id"] for p in nav["pages"]]
    assert "personas" not in ids
    moved = [p for p in nav["pages"] if p["id"] == "translate"][0]
    assert moved["group"] == "device"
    device = [p["id"] for p in nav["pages"] if p["group"] == "device"]
    assert device[0] == "translate", "order 5 puts it first in the group"
    advanced = [g["id"] for g in nav["groups"] if g["level"] == "advanced"]
    assert advanced[0] == "device"
    assert [g for g in nav["groups"] if g["id"] == "maintenance"][0]["label"] == "Upkeep"


def test_the_screen_is_told_what_to_do_with_frame_pages():
    """webui.screen.frame_pages: a distribution's screen lists only the pages it draws, and one row for the rest."""
    assert REG.nav()["screen"] == {"frame_pages": "list"}, "each one, as before"
    assert REG.nav(pages.prefs({"screen": {"frame_pages": "one"}}))["screen"] == {"frame_pages": "one"}
    bad = pages.prefs({"screen": {"frame_pages": "some"}})
    assert bad.frame_pages == "list"
    assert any("webui.screen.frame_pages" in x for x in bad.problems)


def test_the_menu_says_which_pages_a_screen_can_draw():
    items = {p["id"]: p for p in REG.nav()["pages"]}
    described = {p.id for p in REG.pages if p.described is not None}
    assert described, "the panel describes some of its own pages"
    for pid, item in items.items():
        assert item.get("described", False) is (pid in described), pid


def test_a_page_turned_off_answers_nothing(client):
    assert client.get("/api/personas").status_code != 404
    _set_webui({"pages": {"disabled": ["personas"]}})
    assert client.get("/personas").status_code == 404
    assert client.get("/api/personas").status_code == 404, "its routes go too"
    assert "personas" not in [p["id"] for p in _menu(client)["pages"]]
    listed = {p["id"]: p["disabled"] for p in client.get("/api/pages").json()["pages"]}
    assert listed["personas"] is True and listed["about"] is False


def test_a_core_page_cannot_be_turned_off(client):
    _set_webui({"pages": {"disabled": ["plugins"]}})
    assert client.get("/plugins").status_code == 200
    assert any("core page" in x for x in client.get("/api/pages").json()["settings"])


def test_a_change_shows_on_the_next_page_load(client):
    assert "personas" in [p["id"] for p in _menu(client)["pages"]]
    _set_webui({"pages": {"disabled": ["personas"]}})
    assert "personas" not in [p["id"] for p in _menu(client)["pages"]]


# ── webui.branding ───────────────────────────────────────────────────────────
def test_branding_takes_only_known_variables_and_plain_colours():
    brand = branding.read({"name": "My Distro", "colors": {
        "accent": "#1f6feb", "accent-strong": "rgb(17, 88, 199)",
        "bg": "red; } body { display: none", "font": "#000", "ink": "url(x)"}})
    assert brand["name"] == "My Distro"
    assert brand["colors"] == {"accent": "#1f6feb", "accent-strong": "rgb(17, 88, 199)"}
    css = branding.css(brand)
    assert "--accent: #1f6feb;" in css and "display" not in css and "url(" not in css


def test_a_name_with_markup_is_not_used():
    assert branding.read({"name": "<script>x</script>"})["name"] == branding.DEFAULT_NAME
    assert branding.read({"name": "   "})["name"] == branding.DEFAULT_NAME


def test_dark_colours_win_however_dark_mode_was_chosen():
    css = branding.css(branding.read({"colors_dark": {"accent": "#ff8800"}}))
    assert "prefers-color-scheme: dark" in css and ':root[data-theme="dark"]' in css


def test_hard_to_read_colours_are_named():
    assert branding.warnings(branding.read({"colors": {"accent-strong": "#eeeeee"}}))
    assert branding.warnings(branding.read({"colors": {"accent-strong": "#1158c7"}})) == []
    assert branding.contrast("#000000", "#ffffff") == pytest.approx(21.0)


def test_the_branding_as_data_for_a_screen(client):
    _set_webui({"branding": {"name": "My Distro", "colors_dark": {"accent": "#ff8800", "bg": "url(x)"}}})
    got = client.get("/static/branding.json").json()
    assert got == {"name": "My Distro", "logo": None, "colors": {}, "colors_dark": {"accent": "#ff8800"}}


def test_the_panel_wears_the_name_and_colours(client):
    _set_webui({"branding": {"name": "My Distro", "colors": {"accent": "#1f6feb"}}})
    page = client.get("/about").text
    assert "<title>About — My Distro</title>" in page
    assert '<link rel="stylesheet" href="/static/branding.css">' in page
    assert "<h1>My Distro</h1>" in client.get("/").text, "the Dashboard's heading is the name"
    assert "--accent: #1f6feb;" in client.get("/static/branding.css").text
    login = client.get("/login").text
    assert "— My Distro</title>" in login and "<h1>My Distro</h1>" in login
    assert client.get("/api/pages").json()["branding"]["name"] == "My Distro"


def test_without_branding_nothing_changes(client):
    assert "<h1>OpenVoiceOS</h1>" in client.get("/").text
    assert client.get("/static/branding.css").text.strip() == "/* webui.branding */"
    assert client.get("/static/branding/logo").status_code == 404


def test_a_logo_replaces_the_waveform(client, tmp_path):
    logo = tmp_path / "logo.svg"
    logo.write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    _set_webui({"branding": {"logo": str(logo)}})
    page = client.get("/about").text
    assert 'class="brand-logo"' in page and 'class="wave"' not in page
    r = client.get("/static/branding/logo")
    assert r.status_code == 200 and r.headers["content-type"].startswith("image/svg+xml")
    assert r.headers["x-content-type-options"] == "nosniff"


def test_a_logo_is_the_tab_icon_too(client, tmp_path):
    assert 'href="/static/icon-192.png"' in client.get("/about").text, "without a logo: the panel's own"
    logo = tmp_path / "logo.svg"
    logo.write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    _set_webui({"branding": {"logo": str(logo)}})
    for page in (client.get("/about").text, client.get("/login").text):
        assert '<link rel="icon" href="/static/branding/logo" type="image/svg+xml">' in page
        assert 'href="/static/icon-192.png"' not in page


@pytest.mark.parametrize("name, size", [("logo.html", 10), ("logo.png", 600 * 1024)])
def test_a_logo_of_the_wrong_kind_or_size_is_not_served(client, tmp_path, name, size):
    logo = tmp_path / name
    logo.write_bytes(b"x" * size)
    _set_webui({"branding": {"logo": str(logo)}})
    assert client.get("/static/branding/logo").status_code == 404
    assert 'class="wave"' in client.get("/about").text


def test_branding_is_readable_before_sign_in(token_client):
    assert token_client.get("/static/branding.css").status_code == 200


def test_a_section_keeps_the_system_layer_under_the_users():
    merged = configio._deep_merge({"branding": {"name": "My Distro", "colors": {"accent": "#111111"}}},
                                  {"release_channel": "alpha", "branding": {"colors": {"ink": "#000000"}}})
    assert merged == {"branding": {"name": "My Distro", "colors": {"accent": "#111111", "ink": "#000000"}},
                      "release_channel": "alpha"}


# ── turning a page on and off from the About page ────────────────────────────
def test_a_page_is_turned_off_and_on_from_the_panel(token_client):
    import json as _json

    from ovos_webui import configio
    c = token_client
    c.headers["Authorization"] = "Bearer s3cret-token"
    conf = configio.user_config_path()
    assert c.post("/api/pages/personas/enabled", json={"enabled": False}).json()["enabled"] is False
    assert _json.loads(conf.read_text())["webui"]["pages"]["disabled"] == ["personas"]
    assert c.get("/personas").status_code == 404
    assert next(p for p in c.get("/api/pages").json()["pages"] if p["id"] == "personas")["disabled"]
    c.post("/api/pages/personas/enabled", json={"enabled": True})
    assert "disabled" not in _json.loads(conf.read_text())["webui"]["pages"]
    assert c.post("/api/pages/about/enabled", json={"enabled": False}).status_code == 400
    assert c.post("/api/pages/nope/enabled", json={"enabled": False}).status_code == 404


# ── the control panel's own name and colour ──────────────────────────────────
def test_the_panel_name_and_colour_are_set_and_reset(token_client):
    import json as _json

    from ovos_webui import configio
    c = token_client
    c.headers["Authorization"] = "Bearer s3cret-token"
    conf = configio.user_config_path()
    r = c.post("/api/panel/look", json={"name": "My Distro", "accent": "#1F6FEB"})
    assert r.status_code == 200
    look = _json.loads(conf.read_text())["webui"]["branding"]
    assert look["name"] == "My Distro"
    assert look["colors"] == {"accent": "#1f6feb", "accent-strong": "#195bc1"}
    now = c.get("/api/panel/look").json()
    assert now["name"] == "My Distro" and now["accent"] == "#1f6feb" and now["yours"]
    c.post("/api/panel/look", json={"name": "", "accent": ""})
    assert "branding" not in _json.loads(conf.read_text()).get("webui", {})
    assert c.post("/api/panel/look", json={"name": "<b>x</b>"}).status_code == 400
    assert c.post("/api/panel/look", json={"accent": "red"}).status_code == 400
    assert c.post("/api/pages/panel/enabled", json={"enabled": False}).status_code == 400, \
        "the page that turns pages back on stays on"


def test_a_device_can_decide_the_theme_and_the_text_size(token_client):
    import json as _json

    from ovos_webui import configio
    c = token_client
    c.headers["Authorization"] = "Bearer s3cret-token"
    assert '<html lang="en">' in c.get("/about").text
    c.post("/api/panel/look", json={"theme": "dark", "text_size": "large"})
    webui = _json.loads(configio.user_config_path().read_text())["webui"]
    assert webui["theme"] == "dark" and webui["text_size"] == "large"
    page = c.get("/about").text
    assert '<html lang="en" data-theme="dark" data-theme-locked data-text="large" data-text-locked>' in page
    assert c.get("/api/panel/look").json()["theme"] == "dark"
    assert c.post("/api/panel/look", json={"theme": "pink"}).status_code == 400
    c.post("/api/panel/look", json={"theme": "choose", "text_size": "choose"})
    assert '<html lang="en">' in c.get("/about").text
    assert _json.loads(configio.user_config_path().read_text())["webui"]["theme"] == "choose", \
        "choosing is written as such, so it can undo a distribution's choice"


def test_the_recommendations_folder_is_set_from_the_panel(token_client, tmp_path):
    import json as _json

    from ovos_webui import configio
    c = token_client
    c.headers["Authorization"] = "Bearer s3cret-token"
    assert c.post("/api/panel/recommends", json={"path": str(tmp_path / "nope")}).status_code == 400
    (tmp_path / "rec" / "base").mkdir(parents=True)
    (tmp_path / "rec" / "base" / "da.conf").write_text("{}")
    r = c.post("/api/panel/recommends", json={"path": str(tmp_path / "rec")})
    assert r.status_code == 200 and r.json()["distribution"] is True
    assert _json.loads(configio.user_config_path().read_text())["webui"]["recommends"] == str(tmp_path / "rec")
    assert c.post("/api/panel/recommends", json={"path": "openvoiceos"}).json()["distribution"] is False
    c.post("/api/panel/recommends", json={"path": ""})
    assert "recommends" not in _json.loads(configio.user_config_path().read_text())["webui"]


def test_the_largest_upload_is_set_on_the_control_panel_page(token_client):
    import json as _json

    from ovos_webui import configio
    c = token_client
    assert configio.max_upload_mb() == configio.MAX_UPLOAD_MB_DEFAULT == 1024
    assert c.post("/api/panel/uploads", json={"max_mb": 50}).status_code == 401, "needs the token"
    c.headers["Authorization"] = "Bearer s3cret-token"
    assert c.get("/api/panel/uploads").json() == {"max_mb": 1024, "default": 1024, "yours": None}
    for bad in (-1, 1024 * 1024 + 1, "50", 2.5, True):
        assert c.post("/api/panel/uploads", json={"max_mb": bad}).status_code == 422, bad
    assert c.post("/api/panel/uploads", json={"max_mb": 50}).json()["max_mb"] == 50
    assert configio.max_upload_mb() == 50
    assert _json.loads(configio.user_config_path().read_text())["webui"]["max_upload_mb"] == 50
    assert c.post("/api/panel/uploads", json={"max_mb": 0}).json() == {"max_mb": 1024, "default": 1024, "yours": None}
    assert "max_upload_mb" not in _json.loads(configio.user_config_path().read_text())["webui"]


@pytest.mark.parametrize("raw", ["big", 0, -5, True, 10 ** 9, 2.0])
def test_a_largest_upload_that_makes_no_sense_is_the_default(raw):
    _set_webui({"max_upload_mb": raw})
    assert configio.max_upload_mb() == configio.MAX_UPLOAD_MB_DEFAULT


def test_a_host_page_can_show_the_panel_without_its_header():
    """?bare=1 in a frame: the panel's header is left out, its menu stays."""
    from pathlib import Path
    static = Path(pages.__file__).resolve().parent.parent / "static"
    js = (static / "app.js").read_text()
    css = (static / "app.css").read_text()
    assert '"bare"' in js and "ovos-panel-bare" in js
    assert "html.bare body > header { display: none; }" in css
