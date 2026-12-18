"""All about plugins: one of the control panel's own pages – the Plugins page
as it was, beside the described Plugins page (#373) a device's own screen
draws."""
PAGE = {
    "api_version": 1,
    "id": "plugins-all",
    "path": "/plugins-all",
    "title": {"key": "nav.pluginsAll", "label": "All about plugins"},
    "group": "maintenance",
    "order": 11,
    "html": ("ovos_webui.pages.plugins", "page.html"),
    "icon": "icon.svg",
    "heading": {"key": "hdr.plugins", "label": "Plugins"},
    "i18n": ("ovos_webui.pages.plugins", "i18n"),
}
