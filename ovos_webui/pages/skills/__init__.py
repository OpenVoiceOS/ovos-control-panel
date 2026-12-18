"""Skills: one of the control panel's own pages, described in
controlpanel.json (#373) so any screen that draws a skill's page draws it too;
its messages are answered in the panel itself (answers.py). Its page.html stays
for All about skills (skills_all), and its API (a skill's settings, on and off)
as it was."""
from ovos_webui.pages.skills.answers import ANSWERS
from ovos_webui.pages.skills.api import routes

PAGE = {
    "api_version": 1,
    "id": "skills",
    "path": "/skills",
    "title": {"key": "nav.skills", "label": "Skills"},
    # managing skills sits with Plugins, apart from the pages skills bring
    "group": "maintenance",
    "order": 5,
    "described": "controlpanel.json",
    "answers": ANSWERS,
    "icon": "icon.svg",
    "heading": {"key": "hdr.skills", "label": "Skills"},
    "i18n": "i18n",
    "routes": routes,
}
