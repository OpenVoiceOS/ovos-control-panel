# ovos-control-panel documentation

<!-- agent-hint
covers: the list of documentation pages of the control panel, in reading order
source: ovos_webui/pages/, ovos_webui/bundled/, ovos_webui/service.py
generated: no
verify: python3 docs/check_examples.py
see: ../README.md
-->

A web page on the device that shows whether OpenVoiceOS works and changes how it
works.

![The Dashboard, with the menu and a card for each service](img/dashboard-wide.png)

## Quickstart

1. Install the panel as the [README](../README.md) shows.
2. Run `ovos-control-panel` on the device.
3. Open `http://127.0.0.1:8500/` on the device.
4. Press **Setup** in the menu and set an access token in the first step.

## Start here

| Page | What you get there |
| --- | --- |
| [Getting started](getting-started.md) | The first run, from a new device to a first question. |
| [Set up this device](setup.md) | The six steps of the Setup page. |

## Everyday pages

| Page | What you get there |
| --- | --- |
| [Dashboard](dashboard.md) | Which OpenVoiceOS services answer. |
| [Try it](tryit.md) | Send a sentence to the device and see what it does. |
| [Device controls](controls.md) | Volume, microphone, restart and reboot. |
| [Voice and language](voice-settings.md) | The wake word, the voice and the language. |
| [Skills](skills.md) | The skills on the device, their settings, and new ones. |
| [Backup and restore](backup-restore.md) | A copy of your settings, and how to put it back. |
| [About](about.md) | Versions, and the pages that were added. |

## Advanced pages

| Page | What you get there |
| --- | --- |
| [Servers](servers.md) | Your own speech and translation servers. |
| [Translate a skill](translate.md) | Your own words for a skill, in your language. |
| [Intents](intents.md) | What the device understands. |
| [Transformers](transformers.md) | The plugins that change a request or a reply. |
| [Personas](personas.md) | Who answers when no skill does. |
| [Plugins](plugins.md) | Search, install, update and remove plugins. |
| [Updates](updates.md) | Upgrades, the release channel and the package check. |
| [Settings](configuration.md) | The common settings, the whole file and undo. |
| [Send over sound](send-over-sound.md) | Send a command to a device with sound. |

## Pages that need a plugin or an extension

| Page | What you get there |
| --- | --- |
| [Apps](apps.md) | Start and close programs on a device with a screen. |
| [Wallpaper](wallpaper.md) | The background of a device with a screen. |
| [Mark-1 faceplate](mark1.md) | The eyes and the mouth of a Mark-1. |
| [System](system.md) | SSH access and a factory reset. |
| [Sensors](sensors.md) | The readings that the device publishes. |
| [Network](network.md) | Wi-Fi, from the network extension. |
| [Media](media.md) | What the device plays, from the media extension. |

## Reference

| Page | What you get there |
| --- | --- |
| [Security](security.md) | The token, the sign in and what the panel writes. |
| [Accessibility and languages](accessibility.md) | Keyboard, screen reader and interface languages. |
| [The constraints file](constraints.md) | The pinned versions in `constraints.txt`. |
| [Troubleshooting](troubleshooting.md) | Common problems and their fixes. |

## For developers

| Page | What you get there |
| --- | --- |
| [Give your skill or plugin a page](guide-pages.md) | A settings page from one JSON file. |
| [controlpanel.json reference](controlpanel-json.md) | Each key of the page format. |
| [How the panel is put together](pages.md) | Python pages, the menu, branding and configuration. |
| [For other user interfaces](for-other-uis.md) | Draw the same pages in another program. |
