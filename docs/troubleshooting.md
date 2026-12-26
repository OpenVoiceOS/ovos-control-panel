# Troubleshooting

<!-- agent-hint
covers: the common problems of a new device and their fixes
source: ovos_webui/pages/, ovos_webui/installer.py, ovos_webui/health.py
generated: no
verify: grep -q "ovos.pip.install" ovos_webui/installer.py
see: getting-started.md, security.md, plugins.md
-->

Each heading names a symptom. New to the panel? Do
[Getting started](getting-started.md) first.

## A service says "no answer"

![The dashboard with a service down](img/dashboard-degraded.png)

The service is not running, or the message bus is down. When the bus card says
"System connection: not running.", start the bus first. All OpenVoiceOS
services talk through it.

On an `ovos-installer` virtualenv install, the units are often:

```bash
systemctl --user restart ovos-messagebus
systemctl --user restart ovos-core
```

The names depend on how the device was installed. Then reload the
[Dashboard](dashboard.md). A grey "off" card is normal for a part that your
device does not have, such as a screen.

## A valid token is needed

Installs, test questions and device controls always need a token, also on
`127.0.0.1`. Set one on step 1 of **Setup** or on the **Control panel** page.
See [Security](security.md#the-token).

## A plugin is installed but nothing changes

A plugin loads when the service that uses it restarts. Restart the services on
the [Device](controls.md) page, which needs `ovos-PHAL-plugin-system`, or from a
terminal. Where services run in separate containers, restart the container of
that service. A new skill needs no restart: the skills service looks for new
skills about every 30 seconds.

## "Sent" but no sound

The device can have no text-to-speech plugin that works. For example, the plugin
that `tts.module` names is not installed. An install does not select a plugin.
Add a voice on the [Plugins](plugins.md) page. Select it on the
[Voice and language](voice-settings.md) page and restart the services. See
[Getting started](getting-started.md).

## The sign in refuses the token

The token is the value of `webui.access_token` in `mycroft.conf`, or the value
that you gave with `--token`. If you lost it, set a new one on the device:

```json
{"webui": {"access_token": "a new long random string"}}
```

Then restart `ovos-control-panel`.

## An install fails with 503

The panel asks the installer service of the device over the message bus. Check
that `ovos-core`, or the service that owns the environment, runs and is on the
bus. Check that `skills.installer.allow_pip` is on.

## A control is missing on the Device page

A companion plugin gives the volume and the power controls. For example, the
volume needs `ovos-PHAL-plugin-alsa`. The page names the missing plugin and
offers to install it. The microphone mute needs no plugin, only a listener that
runs. The Wi-Fi controls are in the [Network](network.md) extension, not on this
page. The Wi-Fi plugin needs the admin service, `ovos_PHAL_admin`.

![Device controls](img/controls-wide.png)

---
[← Constraints](constraints.md) · [Home](index.md) · [Next →](guide-pages.md)
