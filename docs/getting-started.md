# Getting started

<!-- agent-hint
covers: the first run of a device, from the sign in to a first question
source: ovos_webui/auth.py, ovos_webui/pages/setup/, ovos_webui/pages/tryit/, ovos_webui/pages/controls/
generated: no
verify: python3 docs/check_examples.py
see: setup.md, troubleshooting.md
-->

Use this page to take a new OpenVoiceOS device from the first sign in to a first
question. Do the steps in order.

[Troubleshooting](troubleshooting.md) covers the common first problems.

## 1. Open the web page

Install and start the panel as the [README](../README.md) shows. Then open a
browser on the device:

```
http://127.0.0.1:8500/
```

The panel listens only on the device itself by default. To open it from a phone,
set a token and start the panel with `--host 0.0.0.0`. See
[Security](security.md#open-the-page-from-another-computer). Then use the address
of the device:

```
http://<the address of your device>:8500/
```

**Done:** the Dashboard loads, with a card for the message bus and one for each
service.

## 2. Set an access token

![The Setup page](img/setup-wide.png)

Set an access token before you install a plugin or send the device a command.
A token is a password for this page.

Press **Setup** in the menu. In the first step, type a token of 8 characters or
more and press **Set token**. The [Control panel page](security.md#the-token)
can also generate a long random token for you.

Installs, a spoken test and the device controls need a token. Without one, the
panel refuses them.

**Done:** the Setup page accepts the token.

## 3. Pick your language

On the Setup page, choose the language of the device and press **Save**. The
panel writes `lang` into your configuration. The recommended plugins change to
those for that language.

**Done:** the language box shows your choice.

## 4. Install ears and a voice

![The Plugins page](img/plugins-wide.png)

A device needs two plugins for a conversation:

- a **speech-to-text** plugin turns your voice into text;
- a **text-to-speech** plugin turns the answer into speech.

The Setup page lists the plugins that OpenVoiceOS recommends for your language.
Press **Install** on each one that you want. The page shows a log while the
install runs.

**Done:** both plugins show as installed.

## 5. Restart the services

![The Device page](img/controls-wide.png)

An install does not select the plugin. Before the restart, choose the voice on
[Voice and language](voice-settings.md). Choose the speech-to-text plugin on
**All voice settings**.

A service loads a new plugin when it starts. Open **Device** and restart the
services. This button needs `ovos-PHAL-plugin-system`. Without the plugin,
restart the services from a terminal.

The wake word, the speech-to-text plugin and the silence detector apply when you
save them. They need no restart.

**Done:** the Dashboard shows each service as ready again.

## 6. Test it

![The Try it page](img/tryit-wide.png)

Open **Try it**. Type a simple question, for example `what time is it`, and
press **Send it**. The sentence goes to the device as a spoken sentence does,
without the microphone.

The page shows which skill answered and the words that it said. The device also
speaks the answer.

**Done:** you see the answer and you hear it.

## Next

- [Voice and language](voice-settings.md) changes the wake word and the voice.
- [Personas](personas.md) sets who answers open questions.
- [Backup and restore](backup-restore.md) saves a copy of your settings.

---
[Home](index.md) · [Next →](setup.md)
