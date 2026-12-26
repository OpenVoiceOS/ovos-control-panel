# ovos-control-panel

<!-- agent-hint
covers: what the control panel is, how to install and run it, and where the documentation is
source: pyproject.toml, ovos_webui/service.py, ovos_webui/auth.py
generated: no
verify: python3 docs/check_examples.py
see: docs/index.md
-->

A web page for an [OpenVoiceOS](https://openvoiceos.org) device. The service runs
on the device. The page shows which OVOS services answer, changes settings,
installs skills and plugins, and makes backups.

![The Dashboard, with the menu and a card for each service](docs/img/dashboard-wide.png)

The panel needs no cloud account. Its pages, scripts and styles are in the
package. Some tasks use the internet, for example a package search or an
install.

## Install

PyPI has only prereleases of this package, and the package needs a prerelease of
`ovos-config`:

```bash
uv pip install --prerelease=allow ovos-control-panel
```

Install it in the Python environment that runs OpenVoiceOS.

## Run

```bash
ovos-control-panel
```

Open `http://127.0.0.1:8500/` on the device. To open the page from another
computer, set an access token of 8 characters or more and listen on the network:

```bash
ovos-control-panel --host 0.0.0.0 --token a-long-random-string
```

The command `ovos-webui` starts the same service.

| Flag | Environment variable | Default | Effect |
| --- | --- | --- | --- |
| `--host` | `OVOS_WEBUI_HOST` | `127.0.0.1` | The address to listen on. |
| `--port` | `OVOS_WEBUI_PORT` | `8500` | The port to listen on. |
| `--token` | `OVOS_WEBUI_TOKEN` | none | The access token. It replaces `webui.access_token`. |
| `--hostname` | none | none | One more host name that the page answers to. You can repeat it. |
| `--no-bus` | none | off | Do not connect to the message bus. |

## Run it as a service

Set the token in `mycroft.conf`:

```json
{"webui": {"access_token": "a-long-random-string"}}
```

Write this to `~/.config/systemd/user/ovos-control-panel.service`. Change the
path when the command is in a different environment:

```ini
[Unit]
Description=OpenVoiceOS control panel
After=ovos-messagebus.service
Wants=ovos-messagebus.service

[Service]
Type=simple
ExecStart=%h/.venvs/ovos/bin/ovos-control-panel --host 0.0.0.0
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
```

Then start it:

```bash
systemctl --user daemon-reload
systemctl --user enable --now ovos-control-panel
```

## Security

- The default address is `127.0.0.1`. Only the device itself can open the page.
- Installs, device controls and other sensitive actions always need a token.
- With a token set, the pages need a sign in.
- The panel serves no TLS. Do not put it on the public internet.

[Security](docs/security.md) gives the full rules.

## Documentation

| Page | What you get there |
| --- | --- |
| [Getting started](docs/getting-started.md) | The first run, from install to a first question. |
| [Dashboard](docs/dashboard.md) | Which services answer. |
| [Voice and language](docs/voice-settings.md) | The wake word, the voice and the language. |
| [Skills](docs/skills.md) | The skills on the device, their settings, and new ones. |
| [Plugins](docs/plugins.md) | Install, update and remove plugins. |
| [Security](docs/security.md) | The token, the sign in and what the panel writes. |
| [Give your skill a page](docs/guide-pages.md) | Describe a settings page in one file. |

The [documentation index](docs/index.md) lists all pages.

## Development

```bash
uv venv
uv pip install --python .venv/bin/python --prerelease=allow -e ".[dev]"
.venv/bin/python -m pytest tests -v
```

The browser tests need one more download. [AGENTS.md](AGENTS.md) gives the
command.

## Related projects

- [ovos-config](https://github.com/OpenVoiceOS/ovos-config): the configuration
  layers that this page writes to.
- [ovos-busmon](https://github.com/OpenVoiceOS/ovos-busmon): a view of the
  messages on the bus.
- [ovos-yaml-editor](https://github.com/OpenVoiceOS/ovos-yaml-editor): an editor
  for the configuration file.
- [ovos-plugin-manager](https://github.com/OpenVoiceOS/ovos-plugin-manager): finds
  the plugins on the device.
- [ovos-core](https://github.com/OpenVoiceOS/ovos-core): runs the skills and
  decides which skill answers.

## License

Apache-2.0. See [LICENSE](LICENSE).

## Credits

Developed by [TigreGotico](https://tigregotico.pt) for
[OpenVoiceOS](https://openvoiceos.org).

Developed further by [Andreas Lorensen (andlo)](https://github.com/andlo) and
[Emkay-Voice](https://github.com/emkay-voice): the page registry, pages
brought by skills and plugins, the grouped menu and branding.

Funded by [NGI0 Commons Fund](https://nlnet.nl/project/OpenVoiceOS) /
[NLnet](https://nlnet.nl) under grant agreement No
[101135429](https://cordis.europa.eu/project/id/101135429), through the European
Commission's [Next Generation Internet](https://ngi.eu) programme.
