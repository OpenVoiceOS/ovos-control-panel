# System

<!-- agent-hint
covers: the System page that the panel shows for ovos-phal-plugin-system: SSH and factory reset
source: ovos_webui/bundled/ovos-phal-plugin-system/controlpanel.json
generated: no
verify: grep -q "system.ssh.status" ovos_webui/bundled/ovos-phal-plugin-system/controlpanel.json && grep -q "system.ssh.enable" ovos_webui/bundled/ovos-phal-plugin-system/controlpanel.json && grep -q "system.factory.reset" ovos_webui/bundled/ovos-phal-plugin-system/controlpanel.json && grep -q "\"RESET\"" ovos_webui/bundled/ovos-phal-plugin-system/controlpanel.json
see: backup-restore.md, controlpanel-json.md
-->

The System page turns SSH on or off and starts a factory reset. The panel shows
it when `ovos-phal-plugin-system` 1.0.0 or newer, below 2.0, is installed.

For the location of the device, see
[Voice and language](voice-settings.md#location). The internet status comes
with the [Network](network.md) extension.

## SSH

SSH lets you log in to the device over the network. The card shows whether SSH
is on, and reads the state again every 10 seconds. A button turns SSH on or off
after you confirm.

## Factory reset

A factory reset cannot be undone. You type `RESET` and confirm, and then the
plugin resets the device. It removes the OpenVoiceOS cache, data and log
folders and your `mycroft.conf`, runs the reset script of the device when one is
set, and reboots.

A reset does not uninstall packages. It does not remove every file, such as the
settings of skills or your personas. Do not rely on it to clear a device that
you give away. Make a [backup](backup-restore.md) first when you want to keep
your settings.

Each button needs the access token. See [Security](security.md#the-token).

## If it doesn't work

When a card says that the plugin did not answer, check that the PHAL service
runs. See also [Troubleshooting](troubleshooting.md).

---
[← Mark-1 faceplate](mark1.md) · [Home](index.md) · [Next →](sensors.md)
