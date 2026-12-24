# Accessibility and languages

<!-- agent-hint
covers: keyboard and screen reader support, themes, text size, layout and the interface languages
source: ovos_webui/static/app.js, ovos_webui/static/app.css, ovos_webui/static/i18n/
generated: no
verify: python3 docs/check_examples.py
see: dashboard.md
-->

The panel works with a keyboard and a screen reader, and it shows its text in
the language of the device.

## Keyboard and screen reader

- Each page starts with a **Skip to content** link.
- The keyboard focus has a visible outline.
- Changes of theme and text size are announced to a screen reader.
- The panel reduces motion for a system that asks for less motion.

## Theme and text size

The header has a theme button that moves between match-my-device, dark and
light, and an **A** button that moves between three text sizes. The browser
keeps both choices. A device can fix them with `webui.theme` or the text size
setting on the **Control panel** page, and then the button is hidden.

## Layout

The layout is made for a phone first. At a width of 64rem and more, the menu
is a column on the left, and the Settings fields are in two columns. On a
phone, a **Menu** button opens the menu. A group of the menu with more than 8
pages has a **Find a page** box.

## Languages

The interface follows `lang` in `mycroft.conf`. It reads the file of the base
language, so `pt-PT` and `pt-BR` both use `pt`. A language with no file shows
English.

| Language | Code | Text file |
| --- | --- | --- |
| Portuguese, Portugal | pt-PT | `pt.json` |
| Portuguese, Brazil | pt-BR | `pt.json` |
| Spanish, Colombia | es-CO | `es.json` |
| French | fr-FR | none |
| Italian | it-IT | none |
| German | de-DE | none |
| Dutch | nl-NL | none |
| Danish | da-DK | `da.json` |
| Kabyle | kab | none |
| Hindi | hi-IN | none |
| Bengali | bn-IN | none |
| Marwari | mwr | none |
| Arabic | ar | `ar.json` |
| English | en | `en.json` |

The panel writes right to left for `ar`, `he`, `fa`, `ur`, `ps`, `sd`, `ug`,
`yi`, `dv` and `ckb`, also when the language has no text file.

![The dashboard in Arabic, right to left](img/dashboard-rtl-arabic.png)

![The Settings page in Arabic, right to left](img/config-rtl-arabic.png)

## Add a language

Copy `ovos_webui/static/i18n/en.json` to `<code>.json` and translate the values.
Do the same in the `i18n` folder of each page under `ovos_webui/pages/`. Each
file must have the same keys as `en.json`.

---
[← Security](security.md) · [Home](index.md) · [Next →](constraints.md)
