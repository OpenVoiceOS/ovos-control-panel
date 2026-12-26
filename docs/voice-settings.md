# Voice and language

<!-- agent-hint
covers: the Voice and language page and the All voice settings page
source: ovos_webui/pages/voice/, ovos_webui/voicecfg.py, ovos_webui/system.py
generated: no
verify: grep -q "FIELDS = (\"wake_word\", \"tts_module\", \"tts_fallback\", \"lang\", \"secondary_langs\")" ovos_webui/pages/voice/answers.py
see: configuration.md, transformers.md
-->

This page has pickers for the settings that decide how the device listens and
speaks. Each list shows the current value and only the choices that the device
has.

The panel has two pages for these settings:

- **Voice and language** (`/voice`, in the everyday part of the menu) has the
  wake word, the voice, the language and the location.
- **All voice settings** (`/voice-all`, under **Voice** in the advanced part of
  the menu) adds the voice activity plugin, speech to text, the pipeline order
  and two kinds of transformer.

![The Voice and language page](img/voice-wide.png)

![All voice settings](img/voice-all-wide.png)

![The same page on a phone](img/voice-mobile.png)

## Wake word

The word or phrase that the device listens for before it listens to the rest.
The list holds only the wake words that your configuration has in its
`hotwords` section.

## Listening (voice activity)

On **All voice settings** only. This plugin decides where your speech starts and
stops after the wake word. It does not decide which words you said.

## Speech to text

On **All voice settings** only. The plugin that turns your speech into text,
and an optional fallback. The device uses the fallback only when the first
plugin fails.

## Text to speech

The plugin that speaks the replies, and an optional fallback.
**Hear the current voice** speaks a sample sentence on the device.

## Language

The language that the device speaks and listens in, for example `en-us` or
`pt-pt`. You can add extra languages. The device also tries to understand those.

## Location

**Detect my location** asks `ovos-PHAL-plugin-ipgeo` to find an approximate
location from the public IP address of the device. The lookup can take some
seconds. The plugin saves the result in the layer that OpenVoiceOS writes, which
ranks below your own configuration.

- A `location` in your own configuration wins. **All voice settings** says so,
  and you can remove it on the [Settings](configuration.md) page.
- A system configuration can protect `location` against that layer. The device
  then does not use the result, and **All voice settings** says so.

**Voice and language** does not report these two cases.

## Pipeline order

On **All voice settings** only. The device tries each stage in this order and
stops at the first stage that understands you. Move a stage up or down, remove
it, or add one.

## Transformers

On **All voice settings** only. Turn utterance transformers and metadata
transformers on or off. The [Transformers](transformers.md) page has all six
chains, their order and their settings.

## After a save

The wake word, the speech-to-text plugin and the voice activity plugin apply
when you save them. A change of the pipeline order needs a restart of the
services. A change of the voice can need one. The [Device](controls.md) page
restarts the services when `ovos-PHAL-plugin-system` is installed.

Each save first copies the old configuration file into `.ovos-webui-backups`
beside it.

## This page needs a token

Each change needs the access token. **All voice settings** also needs the token
to show the values. See [Security](security.md).

## If it doesn't work

When the panel refuses a value, the page says why. See
[Troubleshooting](troubleshooting.md).

---
[← Device controls](controls.md) · [Home](index.md) · [Next →](skills.md)
