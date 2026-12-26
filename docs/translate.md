# Translate a skill

<!-- agent-hint
covers: the Translate a skill page and where the translated files are saved
source: ovos_webui/translate.py, ovos_webui/pages/translate/
generated: no
verify: grep -q "TRANSLATABLE_SUFFIXES" ovos_webui/translate.py && grep -q "MAX_LINES = 500" ovos_webui/translate.py
see: skills.md
-->

This page changes what a skill says and hears, in your language. Use it when a
skill does not speak your language, or says something wrong.

![The Translate page](img/translate-wide.png)

![The same page on a phone](img/translate-mobile.png)

## How it works

A skill keeps its words and phrases in files, one set for each language. This
page writes your own set in the data directory of the device:

```
<XDG data>/<base>/resources/<skill id>/<lang>/<file>
```

The installed skill does not change, so an update of the skill does not remove
your words. A skill reads its files when it loads, so restart the OpenVoiceOS
services after you save.

A skill reads your phrase files, such as `.voc` and `.intent`. A skill reads your
`.dialog` files, which hold what it says, only with `ovos-workshop` 9.5.3a1 or
newer, a prerelease. The stable `ovos-workshop` 8.0.0 does not read them.

## Steps

1. **Skill**: choose the skill.
2. **Translate from**: the language to start from.
3. **Translate into**: the language code to write, such as `pt-pt`.
4. **File**: the file to work on. The page edits `.dialog`, `.intent`, `.voc`,
   `.word`, `.list`, `.value` and `.template` files of at most 500 lines.

The page shows the original lines beside yours. Fill in your lines. Press
**Accept** on each line that you fill in, and then save. The page saves your text
only for the accepted lines. It writes the original text for each other line.
**Delete my translation** removes your file.

## A first draft

With a translation plugin installed, **Draft with a translation plugin** fills
in a first version. A drafted line is marked **draft**. Read it, fix it and press
**Accept**.

## If it doesn't work

When no skill is in the list, install a skill from the [Skills](skills.md) page.
See also [Troubleshooting](troubleshooting.md).

---
[← Servers](servers.md) · [Home](index.md) · [Next →](intents.md)
