# Wallpaper

<!-- agent-hint
covers: the Wallpaper page that the panel shows for ovos-phal-plugin-wallpaper-manager
source: ovos_webui/bundled/ovos-phal-plugin-wallpaper-manager/controlpanel.json
generated: no
verify: grep -q "ovos.wallpaper.manager.set.wallpaper" ovos_webui/bundled/ovos-phal-plugin-wallpaper-manager/controlpanel.json && grep -q "ovos.wallpaper.manager.enable.auto.rotation" ovos_webui/bundled/ovos-phal-plugin-wallpaper-manager/controlpanel.json
see: controlpanel-json.md, security.md
-->

The Wallpaper page changes the background of a device with a screen. The panel
shows it when `ovos-phal-plugin-wallpaper-manager` 0.1.0 or newer, below 1.0,
is installed.

![The Wallpaper page](img/wallpaper-wide.png)

![The same page on a phone](img/wallpaper-mobile.png)

## What you can do

- See the current wallpaper and move to the next one.
- Start or stop the automatic change.
- Choose the source of the wallpapers.
- Set a wallpaper from the collection. The list shows addresses, not pictures.
- Set a wallpaper by its address. The plugin downloads and keeps an image from
  an `http` address.

The buttons that change something need the access token. See
[Security](security.md#the-token).

## Where the page comes from

The panel brings this page until the plugin brings its own. See
[Pages the panel brings](controlpanel-json.md#pages-the-panel-brings).

---
[← Apps](apps.md) · [Home](index.md) · [Next →](mark1.md)
