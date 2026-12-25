# Transformers

<!-- agent-hint
covers: the Transformers page: the six chains, bidirectional translation and voice tuning
source: ovos_webui/transformcfg.py, ovos_webui/pages/transformers/
generated: no
verify: python3 docs/check_examples.py
see: voice-settings.md, plugins.md
-->

Transformers are small plugins that change a request or a reply as it moves
through the device. This page turns them on or off, sets their order and edits
their settings.

![The Transformers page](img/transformers-wide.png)

![The same page on a phone](img/transformers-mobile.png)

## The six chains

Each chain has its own section of the configuration:

| Chain | What its plugins change |
| --- | --- |
| `utterance_transformers` | The words that you said, before the device looks for their meaning. |
| `metadata_transformers` | Information that goes with a request. |
| `intent_transformers` | A matched intent, before the skill runs. |
| `audio_transformers` | The captured sound. |
| `dialog_transformers` | The text of a reply, before the device speaks it. |
| `tts_transformers` | The sound of the reply, after text to speech. |

## Turn a plugin on or off

Each chain lists its configured plugins. A checked box means that the plugin is
on. Clear the box to keep the plugin and its settings and stop it. Add an
installed plugin with **Add**. **Remove** takes it out of the chain. Press
**Save chain** to write the changes.

## Set the order

A chain has an order. **Move up** and **Move down** change it. Press **Save
chain**.

## Edit the settings of a plugin

Press **Settings** on a plugin. The page shows its settings as JSON. Change a
value and press **Save settings**. The page refuses text that is not a JSON
object. A save keeps the on or off state of the plugin.

## Bidirectional translation

The first card turns translation in both directions on or off. You speak to the
device in a different language and hear the answer in that language. It adds two
plugins of `ovos-bidirectional-translation-plugin`. One translates your words
into the language of the device. The other translates the reply.

Turn it on and list the languages, separated by commas, such as
`pt-pt, es-es`. The options trust a detected language over the set one, also
translate the extra languages, or ignore a detected language that is not
recognised.

## Voice tuning

**Voice tuning** changes the sound of the voice. Set pitch, tempo, speed,
reverb, bass, treble and volume, and press **Save voice**. A slider at its start
value does not change the sound. **Reset to neutral** puts each slider back. It
needs `ovos-tts-transformer-sox-plugin`.

The panel does not install the translation plugin or the voice tuning plugin.
Install them from a terminal in the environment of the assistant. Only
prerelease versions of the voice tuning plugin exist, so allow prereleases for
it:

```bash
uv pip install ovos-bidirectional-translation-plugin
uv pip install --prerelease=allow ovos-tts-transformer-sox-plugin
```

## After a save

The services load the chains when they start, so restart the OpenVoiceOS
services after a save. The [Device](controls.md) page does that when
`ovos-PHAL-plugin-system` is installed.

## This page needs a token

The page needs the access token to show the settings and to change them. See
[Security](security.md).

---
[← Intents](intents.md) · [Home](index.md) · [Next →](personas.md)
