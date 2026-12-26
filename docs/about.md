# About

<!-- agent-hint
covers: the About page, its version list, links and page list
source: ovos_webui/meta.py, ovos_webui/pages/about/
generated: no
verify: grep -q "def installed_packages" ovos_webui/meta.py && grep -q "beta-technical-manual" ovos_webui/meta.py
see: pages.md, troubleshooting.md
-->

The About page lists what is installed on the device. Use it when you report a
problem.

![The About page](img/about-wide.png)

![The same page on a phone](img/about-mobile.png)

## Common tasks

- **Report a problem:** copy the version list into your report.
- **Find the documentation:** use the links on the page.
- **Check which pages were added:** read **Pages**.

## What it shows

- The version of the panel, and of each package in the environment of the panel
  whose name starts with `ovos`, `hivemind`, `neon`, `mycroft`, `padatious`,
  `padacioso` or `adapt`.
- Links to the OpenVoiceOS documentation and website, ovos-busmon on port 8005,
  ovos-yaml-editor and ovos-config.
- **Pages:** how many pages are the panel's own, and each page that another
  package added, with the package and its version. The page also names the pages
  that did not load, the pages that are turned off, and the settings that the
  panel could not use. See [How the panel is put together](pages.md).
- The credits.

The restart and reboot buttons are on the [Device](controls.md) page.

## If it doesn't work

The list shows only the environment of the panel. A package with a different
name prefix, or in a different environment, is not in the list. See also
[Troubleshooting](troubleshooting.md).

---
[← Backup and restore](backup-restore.md) · [Home](index.md) · [Next →](servers.md)
