"""Skills: one of the control panel's own pages."""
from ovos_webui.pages.skills.api import routes

PAGE = {
    "api_version": 1,
    "id": "skills",
    "path": "/skills",
    "title": {"key": "nav.skills", "label": "Skills"},
    # managing skills sits with Plugins, apart from the pages skills bring
    "group": "maintenance",
    "order": 5,
    "html": "page.html",
    "icon": "icon.svg",
    "heading": {"key": "hdr.skills", "label": "Skills"},
    "i18n": "i18n",
    "routes": routes,
}
