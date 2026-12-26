# Apps

<!-- agent-hint
covers: the Apps page that the panel shows for ovos-phal-plugin-app-launcher
source: ovos_webui/bundled/ovos-phal-plugin-app-launcher/controlpanel.json
generated: no
verify: grep -q "ovos.phal.app_launcher.list" ovos_webui/bundled/ovos-phal-plugin-app-launcher/controlpanel.json && grep -q "ovos.phal.app_launcher.launch" ovos_webui/bundled/ovos-phal-plugin-app-launcher/controlpanel.json && grep -q "ovos.phal.app_launcher.close" ovos_webui/bundled/ovos-phal-plugin-app-launcher/controlpanel.json
see: controlpanel-json.md, security.md
-->

The Apps page starts and closes desktop applications on a device with a screen.
The panel shows it when `ovos-phal-plugin-app-launcher` is installed.

![The Apps page](img/apps-wide.png)

![The same page on a phone](img/apps-mobile.png)

## Launch or close an app

The list shows each application with its name and command. **Launch** starts it
on the screen of the device, and **Close** stops it.

A signed-in user can see the list. **Launch** and **Close** need the access
token. See [Security](security.md#the-token).

## Where the page comes from

The panel brings this page until the plugin brings its own. See
[Pages the panel brings](controlpanel-json.md#pages-the-panel-brings).

---
[← Send over sound](send-over-sound.md) · [Home](index.md) · [Next →](wallpaper.md)
