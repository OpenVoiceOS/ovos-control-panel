"""Plugins: one of the control panel's own pages, described in
controlpanel.json (#373) so any screen that draws a skill's page draws it too;
its messages are answered in the panel itself (answers.py). Its page.html stays
for All about plugins (plugins_all), and its API as it was."""
from ovos_webui.pages.plugins.answers import ANSWERS
from ovos_webui.pages.plugins.api import routes

PAGE = {
    "api_version": 1,
    "id": "plugins",
    "path": "/plugins",
    "title": {"key": "nav.plugins", "label": "Plugins"},
    "group": "maintenance",
    "order": 10,
    "described": "controlpanel.json",
    "answers": ANSWERS,
    "icon": "icon.svg",
    "heading": {"key": "hdr.plugins", "label": "Plugins"},
    "i18n": "i18n",
    "routes": routes,
}
