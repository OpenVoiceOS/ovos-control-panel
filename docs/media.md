# Media

<!-- agent-hint
covers: the ovos-control-panel-media extension and the media provider pages
source: ovos_webui/bundled/
generated: no
verify: grep -q "\"provider\"" ovos_webui/bundled/ovos-media-provider-youtube/controlpanel.json
see: controlpanel-json.md, dashboard.md
-->

The Media page shows what the device plays and controls it. The page is not part
of the panel. It is the
[ovos-control-panel-media](https://github.com/andlo/ovos-control-panel-media)
extension. It offers play and pause, the queue, shuffle and repeat, seeking and
the volume. It works with `ovos-media` and `ovos-plugin-common-play`.

Only prerelease versions of the extension exist. Install it in the environment
of the panel, and restart the panel:

```bash
uv pip install --prerelease=allow ovos-control-panel-media
```

See the README of the extension for its features. The
[Dashboard](dashboard.md) shows whether `ovos-media` answers.

## Media provider pages

A media provider plugin (`ovos-media-provider-*`) adds a source of media. The
panel brings a page for each of these, with a switch that turns the provider on
or off:

- Bandcamp, local files, Music Assistant and news.
- pyradios, SomaFM, SoundCloud and Spotify.
- TuneIn, YouTube and YouTube Music.

See [the provider block](controlpanel-json.md#provider).

---
[← Network](network.md) · [Home](index.md) · [Next →](security.md)
