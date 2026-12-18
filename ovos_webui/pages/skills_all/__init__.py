"""All about skills: one of the control panel's own pages – the Skills page as
it was, with a skill's details and its settings as JSON, beside the described
Skills page (#373) a device's own screen draws."""
PAGE = {
    "api_version": 1,
    "id": "skills-all",
    "path": "/skills-all",
    "title": {"key": "nav.skillsAll", "label": "All about skills"},
    "group": "maintenance",
    "order": 6,
    "html": ("ovos_webui.pages.skills", "page.html"),
    "icon": "icon.svg",
    "heading": {"key": "hdr.skills", "label": "Skills"},
    "i18n": ("ovos_webui.pages.skills", "i18n"),
}
