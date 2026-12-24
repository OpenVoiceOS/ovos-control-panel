# Settings

<!-- agent-hint
covers: the Settings page: the Simple and Advanced tabs, undo and the configuration layers
source: ovos_webui/configio.py, ovos_webui/layers.py, ovos_webui/pages/settings/
generated: no
verify: python3 docs/check_examples.py
see: voice-settings.md, security.md
-->

The Settings page changes your own layer of `mycroft.conf`, the file that
controls how the device behaves. It is at `/config`, in the advanced part of the
menu.

![The Settings page](img/config-wide.png)

![The same page on a phone](img/config-mobile.png)

## Common tasks

- **Change the language, voice or wake word:** open **Simple**, pick the value
  and save.
- **Change a different setting:** use **Advanced**.
- **Go back:** press **Undo my last change**.

## The layers

OpenVoiceOS reads several configuration files and merges them. A later file wins.
The page writes only your own file, and that file holds only what you changed.

**Where a setting comes from** takes the name of a setting and shows which file
gives its value. Use it when a change has no effect.

## Simple

| Field | Key |
| --- | --- |
| Language | `lang` |
| Units | `system_unit` |
| Time format | `time_format` |
| Date format | `date_format` |
| Voice (TTS plugin) | `tts.module` |
| Speech to text plugin | `stt.module` |
| Wake word | `listener.wake_word` |
| Voice activity plugin | `listener.VAD.module` |

The plugin lists hold only installed plugins. The wake word list holds the
entries of the `hotwords` section. Leave a box empty, or choose **Use the
standard value**, to remove the key from your file.

## Advanced

**Advanced** shows your whole file as JSON or YAML. The panel checks the text
before it saves. It refuses text that is not valid, text that is not a mapping,
and YAML anchors and aliases. The panel writes the file as JSON.

**Discard my unsaved edits** reads the file again.

## After a save

Each save first copies the old file into `.ovos-webui-backups` beside it. The
panel also sends the `configuration.patch` message when the bus is up.

Most settings apply when you save. Units, the time format and the date format
need a restart of the OpenVoiceOS services. A change of voice can also need one.
The [Device](controls.md) page restarts the services.

## The access token

The **Control panel** page holds the access token. The Settings page links to it.
See [Security](security.md#the-token).

## If it doesn't work

When the page refuses a save, it says why. See
[Troubleshooting](troubleshooting.md).

---
[← Updates](updates.md) · [Home](index.md) · [Next →](send-over-sound.md)
