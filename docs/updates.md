# Updates, release channel and package check

<!-- agent-hint
covers: the update list, the release channel and the package check on the Plugins page
source: ovos_webui/updates.py
generated: no
verify: grep -q "CACHE_TTL = 24 \* 3600" ovos_webui/updates.py && grep -q "constraints-{c}.txt" ovos_webui/updates.py
see: plugins.md
-->

The Plugins page has three tools: updates, the release channel and the package
check.

![The Plugins page](img/plugins-wide.png)

![The updates section of the Plugins page](img/plugins-updates.png)

## Updates

The panel compares each installed plugin and skill with PyPI and lists those
that have a newer version, each with an **Upgrade** button. An upgrade goes to
the installer service of the device, as an install does, and needs the access
token.

For this list, the panel asks PyPI for one package at most once a day, unless
you press `Check for updates now`. On **All about plugins**, a change of the
release channel also starts a check. The panel sends the ETag of the last
answer, so a package that did not change costs a short answer. When PyPI does
not answer, the page still loads and shows the last answers that it has. **All
about plugins** says that PyPI did not answer when it lists no newer version.

The panel updates only plugins and skills. Upgrade `ovos-core`,
`ovos-audio` and the other core packages with the tools of your distribution.

## Release channel

OpenVoiceOS publishes an alpha release for each merged fix.

- **Steady releases** (default): pip moves only between numbered releases.
- **Latest fixes (alpha)**: installs and upgrades can take the newest alpha.

The panel stores the choice in `webui.release_channel`. A change needs the token.

The installer of the device must follow the same channel. So a change also sets:

- `skills.installer.constraints` to the `constraints-stable.txt` or
  `constraints-alpha.txt` file of
  [ovos-releases](https://github.com/OpenVoiceOS/ovos-releases);
- `skills.installer.allow_alphas`, on for the alpha channel.

The panel keeps a constraints file that you chose by hand, and shows it. When
the installer does not follow the chosen channel, the page offers **Make
installs follow this channel**. The installer services read the setting when
they start, so the page offers to restart the voice services.

## Package check

**Package check**, under **Advanced**, runs `pip check` and shows what pip
reports. An upgrade of the named packages usually clears a conflict. It checks
the packages installed next to the panel.

---
[← Plugins](plugins.md) · [Home](index.md) · [Next →](configuration.md)
