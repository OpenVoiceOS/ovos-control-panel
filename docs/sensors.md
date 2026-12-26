# Sensors

<!-- agent-hint
covers: the Sensors page that the panel shows for ovos-phal-sensors
source: ovos_webui/bundled/ovos-phal-sensors/controlpanel.json
generated: no
verify: grep -q "ovos.phal.sensor" ovos_webui/bundled/ovos-phal-sensors/controlpanel.json && grep -q "ovos.phal.binary_sensor" ovos_webui/bundled/ovos-phal-sensors/controlpanel.json
see: controlpanel-json.md
-->

The Sensors page shows readings from the sensors of the device, such as a
temperature or the processor load. The panel shows it when the
`ovos-PHAL-sensors` package is installed.

![The Sensors page](img/sensors-wide.png)

![The same page on a phone](img/sensors-mobile.png)

## How it works

The plugin sends a message each time a sensor changes. The panel keeps the last
value of each sensor. It starts to listen when the page first opens, so a sensor
appears after its next report.

**Readings** lists each sensor with its value and unit. **On or off** lists
each sensor that has two states.

A signed-in user can see the page. It needs no access token.

The panel does not install `ovos-PHAL-sensors`. Install it from a terminal.
Only prerelease versions exist:

```bash
uv pip install --prerelease=allow ovos-PHAL-sensors
```

## Where the page comes from

The panel brings this page until the plugin brings its own. See
[Pages the panel brings](controlpanel-json.md#pages-the-panel-brings).

---
[← System](system.md) · [Home](index.md) · [Next →](network.md)
