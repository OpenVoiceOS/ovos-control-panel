# Dashboard

<!-- agent-hint
covers: the Dashboard page, its service cards and their states
source: ovos_webui/health.py, ovos_webui/pages/dashboard/page.html, ovos_webui/static/app.js
generated: no
verify: python3 docs/check_examples.py
see: troubleshooting.md
-->

The Dashboard shows whether the device works. Open it first when you are not
sure that something runs.

![The Dashboard with each service ready](img/dashboard-wide.png)

![The same page on a phone](img/dashboard-mobile.png)

## Common tasks

- **Check that the device is healthy.** Open the Dashboard. A green box says
  "Everything looks healthy." A red box says "Some parts need attention." and
  gives the number of core services that did not answer.
- **Find out why a skill does not answer.** Look for a card that does not show
  "ready".
- **Watch a service finish its start.** Press **Check again**. The page does not
  check again on its own.

## What it shows

The first card shows the connection to the message bus. Each OpenVoiceOS service
talks through the bus. When the bus is down, no other check can answer. Start
the message bus first.

Then the page shows one card for each service:

| Card | Service | Message |
| --- | --- | --- |
| Skills | `skills` | `mycroft.skills.is_ready` |
| Intents | `intents` | `mycroft.intents.is_ready` |
| Audio | `audio` | `mycroft.audio.is_ready` |
| Media | `media` | `mycroft.media.is_ready` |
| Listener | `voice` | `mycroft.voice.is_ready` |
| GUI | `gui_service` | `mycroft.gui_service.is_ready` |
| PHAL | `PHAL` | `mycroft.PHAL.is_ready` |

**Technical name** on a card shows its message.

## The states

| State | Meaning |
| --- | --- |
| ready | The service runs and finished its start. |
| starting | The service runs but is not ready. |
| no answer | The service did not answer. |
| not ready | The service answered that it is not alive. Only the English interface shows this text. Other languages show their text for "no answer". |
| off | An optional part did not answer. The card is grey. |
| waiting | The message bus is down, so the panel did not ask. |

Four parts are optional: Media, Listener, GUI and PHAL. A device without a
screen has no GUI service. When an optional part does not answer, its card shows
"off" with one line of explanation. A device that uses `ovos-simple-listener`
shows "off" for the listener, because that service reports no status.

Of the services, only Skills, Intents and Audio turn the box at the top red. The
box is also red, with "Your device isn't responding.", when the message bus is
down.

A device can leave out a service on purpose, with `webui.absent_services`:

```json
{"webui": {"absent_services": ["audio"]}}
```

The panel then does not ask that service and does not count it. The page says
"Not on this device, on purpose".

## The other parts of the page

- **Your setup** shows the wake word, the speech-to-text plugin, the voice and
  the language. It shows only when the panel can read them, which needs an
  access token.
- When the device has no token, the page says so and links to the token step of
  [Setup](setup.md).

## How the check works

The page sends `mycroft.<name>.is_alive` and then `mycroft.<name>.is_ready` to
each service. It waits one second for each answer. It asks all the services at
the same time.

## If something is down

The page shows commands to read the log of a service and to start it again:

```bash
journalctl --user -u ovos-skills -n 100
systemctl --user restart ovos-skills
```

The names of the units depend on how the device was installed. An ovos-installer
install in a virtual environment names the skills service `ovos-core`.

To see the messages on the bus, use
[ovos-busmon](https://github.com/OpenVoiceOS/ovos-busmon). The Dashboard links to
port 8005 of the same device. The link works only when ovos-busmon is installed
and runs.

## What this page does not do

The Dashboard does not measure how fast the device answers. It does not restart
services and it does not show logs. The panel does not run a shell command from
a web request. The [Device](controls.md) page can restart the services when the
system plugin is installed.

## If it doesn't work

See [Troubleshooting](troubleshooting.md).

---
[← Set up this device](setup.md) · [Home](index.md) · [Next →](tryit.md)
