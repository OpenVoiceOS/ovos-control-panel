"""Device: one of the control panel's own pages, described in controlpanel.json
(#373) so any screen that draws a skill's page draws it too; its messages are
answered in the panel itself (answers.py). Its API from before stays."""
from ovos_webui.pages.controls.answers import ANSWERS
from ovos_webui.pages.controls.api import routes

PAGE = {
    "api_version": 1,
    "id": "controls",
    "path": "/controls",
    "title": {"key": "nav.controls", "label": "Device"},
    "group": "everyday",
    "order": 40,
    "described": "controlpanel.json",
    "answers": ANSWERS,
    "icon": "icon.svg",
    "heading": {"key": "hdr.controls", "label": "Device controls"},
    "i18n": "i18n",
    "routes": routes,
}
