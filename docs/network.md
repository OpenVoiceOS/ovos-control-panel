# Network

<!-- agent-hint
covers: the ovos-control-panel-network extension and what it needs
source: ovos_webui/pypi.py, ovos_webui/pages/
generated: no
verify: grep -q "ovos-control-panel-" ovos_webui/pypi.py
see: plugins.md
-->

The Network page shows whether the device is online and lists the Wi-Fi networks
near it. You can join, leave or forget a network. The page is not part of the
panel. It is the
[ovos-control-panel-network](https://github.com/andlo/ovos-control-panel-network)
extension.

Only prerelease versions of the extension exist. Install it in the environment
of the panel, and restart the panel:

```bash
uv pip install --prerelease=allow ovos-control-panel-network
```

Wi-Fi needs `ovos-PHAL-plugin-network-manager` on the device. The internet check
needs `ovos-PHAL-plugin-connectivity-events`. See the README of the extension
for its features.

---
[← Sensors](sensors.md) · [Home](index.md) · [Next →](media.md)
