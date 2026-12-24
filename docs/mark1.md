# Mark-1 faceplate

<!-- agent-hint
covers: the plain Mark-1 faceplate page and the ovos-control-panel-mark1 extension
source: ovos_webui/bundled/ovos-phal-plugin-mk1/controlpanel.json
generated: no
verify: grep -q "enclosure.eyes.on" ovos_webui/bundled/ovos-phal-plugin-mk1/controlpanel.json && grep -q "enclosure.mouth.text" ovos_webui/bundled/ovos-phal-plugin-mk1/controlpanel.json && grep -q "enclosure.system.reset" ovos_webui/bundled/ovos-phal-plugin-mk1/controlpanel.json
see: controlpanel-json.md, plugins.md
-->

A Mark-1 has two LED rings for eyes and an LED grid for a mouth. When
`ovos-phal-plugin-mk1` 0.1.0 or newer, below 1.0, is installed, the panel shows a
**Mark-1 faceplate** page.

## The plain page

The panel brings a plain page for the plugin (see
[Pages the panel brings](controlpanel-json.md#pages-the-panel-brings)):

- **Eyes:** on, off, blink, narrow, spin and reset.
- **Colour:** blue, green, red or white.
- **Brightness:** three levels.
- **Mouth:** scroll a text, or reset the mouth.
- **System:** mute, unmute, blink and reset the faceplate.

The page sends these as `enclosure.*` bus messages and reads no answer. The
buttons need the access token.

## The editors: ovos-control-panel-mark1

The drawing editors and the animations are a panel extension of their own,
`ovos-control-panel-mark1`. Only prerelease versions exist, so allow
prereleases:

```bash
uv pip install --prerelease=allow ovos-control-panel-mark1
```

Run this in the environment of the panel, and restart the panel. Its page takes
the place of the plain page. See its README for the features.

---
[← Wallpaper](wallpaper.md) · [Home](index.md) · [Next →](system.md)
