# Plugins

<!-- agent-hint
covers: the Plugins page, All about plugins, how an install runs and where it goes
source: ovos_webui/pages/plugins/, ovos_webui/installer.py, ovos_webui/pypi.py
generated: no
verify: python3 docs/check_examples.py
see: updates.md, skills.md, security.md
-->

The Plugins page finds OpenVoiceOS plugins, such as voices and speech-to-text
engines, and installs or removes them. Skills have their own
[Skills](skills.md) page.

![The Plugins page](img/plugins-wide.png)

![The same page on a phone](img/plugins-mobile.png)

The panel has two pages for plugins:

- **Plugins** (`/plugins`) has updates, the release channel, the recommended
  plugins, a search and the package check.
- **All about plugins** (`/plugins-all`) also shows the install log and checks
  what an install would change.

## Common tasks

- **Add a voice or a speech-to-text plugin:** look under **Recommended for your
  language** first.
- **Remove a plugin:** find it under **Find a plugin** and press **Remove**.

## Recommended for your language

The page lists the plugins that OpenVoiceOS recommends for the language of the
device. The lists ship with `ovos-config`, or with the distribution of the
device. See
[A distribution's own recommendations](pages.md#a-distributions-own-recommendations).

## Find a plugin

**Find a plugin** lists the plugins of the [OVOS release](skills.md#the-ovos-release)
without a search word, and searches all of PyPI with one. When a
[store](skills.md#stores) is set, it searches the first store. **All about
plugins** has a **Show** list to choose where to look.

The panel installs only OpenVoiceOS plugin families and skills, such as
`ovos-tts-plugin-*`, `ovos-stt-plugin-*`, `ovos-phal-plugin-*` and
`ovos-skill-*`. A package with a different name is not offered.

The panel reads the package list from PyPI and keeps it for 24 hours. With
`webui.pypi_index`, the search and the package details use your own mirror:

```json
{"webui": {"pypi_index": "https://devpi.example.org/root/pypi"}}
```

The update check always uses `pypi.org`.

## Install and remove

**Install** starts the install. One install runs at a time, and the page shows
its progress. An install or a removal always needs the access token. See
[Security](security.md).

After an install or a removal, restart the service that uses the plugin. The
[Device](controls.md) page restarts the services.

## Before an install

On **All about plugins**, **All about skills** and **Setup**, a panel that runs
next to the assistant first asks pip what the install would do
(`pip install --dry-run`, with the constraints file and the options of the
installer of the device). When the install would downgrade an OpenVoiceOS
package, the page lists each one with both versions and asks you to confirm.
When pip cannot work out the install, the page says so.

## Where installs run

The panel does not install a package itself. It asks the installer service of
the device over the message bus, with `ovos.pip.install` or
`ovos.pip.uninstall`. The service runs pip in its own environment. The
`skills.installer` configuration controls it, and `allow_pip` must be on.

Without a bus connection, an install fails with HTTP 503.

By default, each installer that hears the request installs the package. A
device where the services have separate environments can address one service:

```json
{"webui": {"install_services": {"tts": "ovos_audio", "media": "broadcast"}}}
```

With this block, the panel sends `ovos.pip.install.<service>`. Set it only when
the services answer that topic. A service that does not answer makes the job
wait until it times out. The block turns this on for every family:

| Family | Service |
| --- | --- |
| `tts`, `dialog_transformer` | `ovos_audio` |
| `stt`, `wake_word`, `vad`, `microphone`, `audio_transformer` | `ovos_dinkum_listener` |
| `gui` | `ovos_gui` |
| `phal`, `home`, `calendar` | `ovos_PHAL` |
| `phal_admin` | `ovos_PHAL_admin` |

Each other family stays broadcast, among them `skill`, `solver`, `persona`,
`pipeline`, `utterance_transformer`, `lang_detect`, `translate` and `media`.
A value of `broadcast` keeps a family broadcast.

A PHAL plugin that needs root, such as the Wi-Fi plugin, uses the key
`phal_admin`.

`panel_page` is the family of the panel extensions (`ovos-control-panel-*`). The
panel loads them. Where the panel runs in its own container, install them in
that container from a terminal. Restart the panel to see the new page.

## If it doesn't work

When an install reports no connection, check the [Dashboard](dashboard.md)
first. See also [Troubleshooting](troubleshooting.md).

---
[← Personas](personas.md) · [Home](index.md) · [Next →](updates.md)
