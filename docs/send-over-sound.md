# Send over sound

<!-- agent-hint
covers: the Send over sound page, its actions and the ggwave listener on the receiving device
source: ovos_webui/pages/sound/
generated: no
verify: grep -q "SSID:" ovos_webui/pages/sound/page.html && grep -q "PSWD:" ovos_webui/pages/sound/page.html && grep -q "PIP:" ovos_webui/pages/sound/page.html && grep -q "RMPIP:" ovos_webui/pages/sound/page.html && grep -q "GHS:" ovos_webui/pages/sound/page.html && grep -q "SPEAK:" ovos_webui/pages/sound/page.html && grep -q "UTT:" ovos_webui/pages/sound/page.html && grep -q "BUS:" ovos_webui/pages/sound/page.html && grep -q "JSON:" ovos_webui/pages/sound/page.html
see: security.md
-->

This page sends a command to a nearby OpenVoiceOS device as a sound. The sound
needs no network. The other device hears it with its microphone and acts on it.

![The Send over sound page](img/sound-wide.png)

![The same page on a phone](img/sound-mobile.png)

## What the receiving device needs

The receiving device needs the `ovos-audio-transformer-plugin-ggwave` plugin,
with its listener on. The listener is off by default. The sound format is
[ggwave](https://github.com/ggerganov/ggwave).

Turn the listener on in one of these ways:

- **By voice:** say "enable ggwave". This needs the `ovos-skill-ggwave` skill.
  The sentence "disable ggwave" does not turn the listener off
  ([issue #97](https://github.com/OpenVoiceOS/ovos-skill-ggwave/issues/97)).
  Press **Stop listening** on this page instead.
- **On this page:** press **Start listening** or **Stop listening** under
  **Device listening**. These buttons act on the device that runs the panel, and
  need the access token.
- **In the configuration:** set `start_enabled` under
  `ovos-audio-transformer-plugin-ggwave`.

Turn the listener off after you send. Plugin releases 1.1.0a1 and newer turn it
off after `listen_timeout` seconds, 300 by default, and 0 keeps it on. A
listener that starts with `start_enabled` stays on. The stable release 0.0.5
keeps it on until you turn it off.

## Actions

Choose an action, fill in its fields and press **Play sound**.

| Action | What the receiver does with it |
| --- | --- |
| Send Wi-Fi credentials | Joins the network. It needs `ovos-PHAL-plugin-network-manager`. |
| Install a plugin | Installs the PyPI package that you name. |
| Uninstall a plugin | Removes the package. |
| Install a skill (GitHub) | Installs the skill from `owner/repo` or a URL. |
| Say something | Speaks your text. |
| Send a command | Acts as if you said the text. |

**Advanced** holds two more actions. One sends a bus message type with no data.
The other sends a complete bus message as JSON.

Wi-Fi goes as two sounds, the name and then the password. Tick the open network
box for a network with no password.

## Sound settings

- **Volume** sets how loud the sound is.
- **Near-silent (ultrasound)** uses a pitch that most people cannot hear. The
  receiver needs a good microphone.

The browser makes the sound. Hold the sending device close to the microphone of
the receiver, in a quiet room.

## Security

Every microphone that is near enough hears the sound, also on other devices.
The sound carries a Wi-Fi password in the clear, and anyone who records it can
decode it. Do not send anything that you would not say out loud.

## If it doesn't work

Check that the plugin is installed and its listener is on. Move the devices
closer together and turn off the near-silent setting. See also
[Troubleshooting](troubleshooting.md).

---
[← Settings](configuration.md) · [Home](index.md) · [Next →](apps.md)
