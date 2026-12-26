# Device controls

<!-- agent-hint
covers: the Device page: volume, microphone, power and companion plugins
source: ovos_webui/pages/controls/, ovos_webui/devicecontrol.py, ovos_webui/phal.py
generated: no
verify: grep -q "system.mycroft.service.restart" ovos_webui/pages/controls/answers.py && grep -q "\"reboot\": \"system.reboot\"" ovos_webui/pages/controls/answers.py
see: system.md, security.md
-->

The Device page sets the volume, mutes the microphone, and restarts the device.
Some controls need a plugin, and the page offers to install it.

![The Device page](img/controls-wide.png)

![The same page on a phone](img/controls-mobile.png)

## Common tasks

- **Change the volume or mute the device.** Use the slider and **Mute**.
- **Stop the device from listening.** Press **Mute the microphone**.
- **Restart the services or reboot.** Use the buttons under **Power** and
  confirm.

## Volume and microphone

The volume uses the `mycroft.volume.*` messages. The microphone uses the
`mycroft.mic.*` messages. When nothing answers, the page says that the device did
not report a volume. For the microphone, it shows "The microphone is on." also
when the listener does not answer.

The volume needs an audio plugin, `ovos-PHAL-plugin-alsa`. Without it, the page
shows no slider. The microphone mute is part of the listener and needs no plugin.

## Power

**Restart the voice services** sends `system.mycroft.service.restart`.
**Reboot the device** sends `system.reboot`. `ovos-PHAL-plugin-system` acts on both messages. The page asks
you to confirm before it sends one.

## Companion plugins

The page lists the plugins for volume, power, system, Wi-Fi setup and send over
sound. It shows whether each one is installed, and offers to install a missing
one. `webui.companions` limits which missing plugins the page offers. See
[configuration](pages.md#what-the-device-leaves-out-and-who-may-frame-the-panel).

The Wi-Fi plugin runs with the admin service, the `ovos_PHAL_admin` process of
the `ovos-PHAL` package. To install the plugin is not enough: the admin service
must run too.

## This page needs a token

The volume, the microphone, the power buttons and an install need the access
token. See [Security](security.md).

## If it doesn't work

Install the plugin that the page names, or see
[Troubleshooting](troubleshooting.md).

---
[← Try it](tryit.md) · [Home](index.md) · [Next →](voice-settings.md)
