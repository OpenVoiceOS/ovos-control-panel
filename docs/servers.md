# Servers

<!-- agent-hint
covers: the Servers page and the server lists of speech to text, text to speech and translation
source: ovos_webui/servers.py, ovos_webui/pages/servers/
generated: no
verify: grep -q "ovos-stt-plugin-server" ovos_webui/servers.py && grep -q "ovos-tts-plugin-server" ovos_webui/servers.py && grep -q "ovos-translate-plugin-server" ovos_webui/servers.py && grep -q "MAX_URLS = 10" ovos_webui/servers.py
see: configuration.md
-->

The Servers page points speech to text, text to speech and translation at
servers that you run, in place of the public servers of each plugin.

![The Servers page](img/servers-wide.png)

![The same page on a phone](img/servers-mobile.png)

## What it needs

A list takes effect only when the device uses the server plugin of that engine:

| Engine | Server plugin | Package | Setting |
| --- | --- | --- | --- |
| Speech to text | `ovos-stt-plugin-server` | `ovos-stt-plugin-server` | `stt.<module>.urls` |
| Text to speech | `ovos-tts-plugin-server` | `ovos-tts-plugin-server` | `tts.<module>.host` |
| Translation | `ovos-lang-detector-plugin-server` and `ovos-translate-plugin-server` | `ovos-translate-server-plugin` | `language.<module>.host` |

The panel installs the first two packages. Install
`ovos-translate-server-plugin` from a terminal.

Set the plugin on the [Settings](configuration.md) page first. The page writes
the list under the module that the configuration names. A panel that runs next
to the assistant leaves out an engine when the plugin that the configuration
names is not installed. It does not check that this plugin is a server plugin.

## Edit a list

Each engine has a section with its plugin, its servers in order, and a field to
add one. **Move up**, **Move down** and **Remove** change the list. **Save**
writes it. A list holds at most 10 addresses.

The page tells you that the device tries the servers in order, and uses the next
one when a server does not answer. With an empty list, the plugin uses its own
public servers.

## No secrets

The page stores only server addresses. Set the keys of a server in the
configuration of the plugin, on the [Settings](configuration.md) page.

## This page needs a token

The page needs the access token to show the lists and to save them. See
[Security](security.md).

## If it doesn't work

Check the address and check that the device can reach the server. See also
[Troubleshooting](troubleshooting.md).

---
[← About](about.md) · [Home](index.md) · [Next →](translate.md)
