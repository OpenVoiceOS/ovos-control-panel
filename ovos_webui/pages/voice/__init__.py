"""Voice and language: one of the control panel's own pages, described in
controlpanel.json (#373) so any screen that draws a skill's page draws it too;
its messages are answered in the panel itself (answers.py). Its page.html
stays for All voice settings (voice_all), and its API (location) as it was."""
from ovos_webui.pages.voice.answers import ANSWERS
from ovos_webui.pages.voice.api import routes

PAGE = {
    "api_version": 1,
    "id": "voice",
    "path": "/voice",
    "title": {"key": "nav.voice", "label": "Voice and language"},
    "group": "everyday",
    "order": 60,
    "described": "controlpanel.json",
    "answers": ANSWERS,
    "icon": "icon.svg",
    "heading": {"key": "voice.title", "label": "Voice and language"},
    "i18n": "i18n",
    "routes": routes,
}
