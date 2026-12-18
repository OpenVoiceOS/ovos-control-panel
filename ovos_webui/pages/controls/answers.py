"""The Device page's answers (``ovos.webui.device.…``), in the panel itself
(described.answer_here): the volume, the microphone, power, and the companion
plugins that bring them – the same bus messages and installer the page has
always used.
"""
from __future__ import annotations

from typing import Any

#: The power actions: the bus message PHAL acts on.
POWER = {"restart_services": "system.mycroft.service.restart", "reboot": "system.reboot"}


def get(_data: dict, r=None) -> dict[str, Any]:
    from ovos_webui import devicecontrol, phal
    bus = r.need_bus()
    vol = devicecontrol.get_volume(bus)
    mic = devicecontrol.get_mic(bus)
    caps = phal.capability_status()["capabilities"]
    can = lambda k: bool((caps.get(k) or {}).get("installed"))  # noqa: E731
    return {
        "volume": vol["percent"], "known": vol["percent"] is not None, "muted": bool(vol["muted"]),
        "mic_known": mic["muted"] is not None, "mic_muted": bool(mic["muted"]),
        "can_volume": can("volume"), "need_volume": not can("volume"),
        "can_power": can("power"), "need_power": not can("power"),
    }


def volume(data: dict, r=None) -> dict[str, Any]:
    from ovos_webui import devicecontrol
    try:
        percent = int(data.get("volume"))
    except (TypeError, ValueError):
        raise ValueError("the volume must be a whole number from 0 to 100") from None
    devicecontrol.set_volume(r.need_bus(), percent)
    return get({}, r)


def mute(data: dict, r=None) -> dict[str, Any]:
    from ovos_webui import devicecontrol
    devicecontrol.set_mute(r.need_bus(), bool(data.get("muted")))
    return {}


def mic(data: dict, r=None) -> dict[str, Any]:
    from ovos_webui import devicecontrol
    devicecontrol.set_mic_mute(r.need_bus(), bool(data.get("muted")))
    return {}


def power(data: dict, r=None) -> dict[str, Any]:
    from ovos_bus_client.message import Message
    msg = POWER.get(str(data.get("action")))
    if msg is None:
        raise ValueError("there is no such action")
    r.need_bus().emit(Message(msg, {}, {"source": "ovos-webui"}))
    return {}


def companions(_data: dict, _r=None) -> dict[str, Any]:
    from ovos_webui import phal
    caps = phal.capability_status()["capabilities"]
    items = []
    for key, c in caps.items():
        if not c["installed"] and c.get("offered") is False:
            continue   # a companion this distribution does not offer, and not installed: no place here
        items.append({"id": key, "label_key": f"{key}.label", "hint_key": f"{key}.hint",
                      "package": c["provider"] or c["suggest"], "installed": c["installed"],
                      "state": "present" if c["installed"] else "absent", "admin": bool(c["needs_admin"])})
    return {"items": items}


def install(data: dict, r=None) -> dict[str, Any]:
    from ovos_webui import installer, phal
    caps = phal.capability_status()["capabilities"]
    c = caps.get(str(data.get("id")))
    if c is None or c["installed"]:
        raise ValueError("there is nothing to install for that")
    try:
        installer.INSTALLER.install(c["suggest"], bus=r.bus())
    except (installer.UnsafePackageName, installer.InstallerBusy, installer.InstallerUnavailable,
            LookupError, OSError) as err:
        raise ValueError(str(err)) from None
    return {}


def job(_data: dict, r=None) -> dict[str, Any]:
    """How the installer's job is going: a companion being installed, here or
    from another page (the job block)."""
    from ovos_webui import described, installer
    return described.job_answer(installer.INSTALLER.latest())


ANSWERS = {
    "ovos.webui.device.get": get,
    "ovos.webui.device.volume": volume,
    "ovos.webui.device.mute": mute,
    "ovos.webui.device.mic": mic,
    "ovos.webui.device.power": power,
    "ovos.webui.device.companions": companions,
    "ovos.webui.device.install": install,
    "ovos.webui.device.job": job,
}
