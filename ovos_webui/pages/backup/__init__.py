"""Backup: one of the control panel's own pages, described in controlpanel.json
(#373) so any screen that draws a skill's page draws it too; its messages are
answered in the panel itself (answers.py). Its API from before stays."""
from ovos_webui.pages.backup.answers import ANSWERS
from ovos_webui.pages.backup.api import routes

PAGE = {
    "api_version": 1,
    "id": "backup",
    "path": "/backup",
    "title": {"key": "nav.backup", "label": "Backup"},
    "group": "everyday",
    "order": 80,
    "described": "controlpanel.json",
    "answers": ANSWERS,
    "icon": "icon.svg",
    "heading": {"key": "hdr.backup", "label": "Backup and restore"},
    "i18n": "i18n",
    "routes": routes,
}
