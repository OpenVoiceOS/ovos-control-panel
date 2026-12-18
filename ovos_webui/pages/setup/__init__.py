"""Setup: one of the control panel's own pages. The browser shows the guide
as it always has (page.html), with a distribution's own steps (webui.setup);
its own steps are also described in controlpanel.json (#373), so a device's
own screen can walk through the same guide (ovos-gui-web's settings guide),
answered in the panel itself (answers.py)."""
from ovos_webui.pages.setup.answers import ANSWERS

PAGE = {
    "api_version": 1,
    "id": "setup",
    "path": "/setup",
    "title": {"key": "nav.setup", "label": "Setup"},
    "group": "everyday",
    "order": 20,
    "described": "controlpanel.json",
    "answers": ANSWERS,
    "html": "page.html",
    "icon": "icon.svg",
    "heading": {"key": "hdr.setup", "label": "Set up this device"},
    "i18n": "i18n",
}
