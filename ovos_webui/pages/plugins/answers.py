"""The Plugins page's answers (``ovos.webui.plugins.…``), in the panel itself
(described.answer_here): updates and the release channel, the plugins
recommended for the device's language, finding more, and the installer – the
same functions the page has always used.
"""
from __future__ import annotations

import threading
from typing import Any

#: A sweep of PyPI for newer versions, run in the background (it can take a minute)
_SWEEP: dict[str, Any] = {"running": False}


def _sweep(refresh: bool) -> None:
    from ovos_webui import updates
    if _SWEEP["running"]:
        return
    _SWEEP["running"] = True

    def run():
        try:
            updates.check_updates(refresh=refresh)
        finally:
            _SWEEP["running"] = False
    threading.Thread(target=run, daemon=True).start()


def updates_(_data: dict, r=None) -> dict[str, Any]:
    """The installed OVOS packages with a newer version, from the cache: the
    page answers at once, and the first look starts a sweep in the background."""
    from ovos_webui import updates
    from ovos_webui.pypi import classify, installed_versions
    found = updates._check_updates_locked(False, classify, installed_versions, cache_only=True)
    if not found.get("packages") or any(p.get("latest") is None for p in found["packages"]):
        _sweep(False)
    behind = [{"name": p["name"], "installed": p.get("installed") or "", "latest": p["latest"]}
              for p in found.get("packages") or [] if p.get("outdated")]
    state = "checking" if _SWEEP["running"] else ("behind" if behind else "ok")
    return {"packages": behind, "count": len(behind), "state": state, "offline": bool(found.get("offline"))}


def recheck(_data: dict, r=None) -> dict[str, Any]:
    """Ask PyPI again, in the background; the list follows when it is done."""
    _sweep(True)
    return {"state": "checking"}


def channel(data: dict, r=None) -> dict[str, Any]:
    """The release channel; with ``channel`` in the data, change it."""
    from ovos_webui import updates
    if data.get("follow"):
        # the channel as it is, written again: the installer follows it too
        data = {"channel": updates.release_channel()}
    if data.get("channel"):
        wanted = str(data["channel"])
        if wanted not in updates.CHANNELS:
            raise ValueError("that is not a release channel")
        updates.set_release_channel(wanted, bus=r.bus() if r else None)
    now = updates.release_channel()
    inst = updates.installer_follows()
    custom = inst.get("custom") or ""
    return {"channel": now, "stable": now == "stable", "alpha": now == "alpha", "custom": custom,
            # installs on this device don't follow the channel yet: one tap makes them
            "behind": not inst.get("follows") and not custom}


def restart(_data: dict, r=None) -> dict[str, Any]:
    """Restart the voice services, so a new plugin or channel is used."""
    from ovos_bus_client.message import Message
    r.need_bus().emit(Message("system.mycroft.service.restart"))
    return {}


def recommended(_data: dict, r=None) -> dict[str, Any]:
    """The plugins recommended for the device's language: installed, in use."""
    from ovos_webui import configio, recommends
    from ovos_webui.pypi import installed_versions
    merged = configio.read_merged_config()
    lang = merged.get("lang") or "en-us"
    have = installed_versions()
    data = recommends.for_language(lang)
    rows = []
    for p in recommends.recommended_plugins(lang, data):
        installed = p["module"].lower() in have
        used = recommends.in_use(merged, p["section"], p["module"])
        rows.append({"module": p["module"], "section": p["section"], "installed": installed, "in_use": used,
                     "state": "in_use" if used else ("installed" if installed else "absent")})
    return {"plugins": rows, "lang": lang}


def where(q: str, kind: str = "") -> dict[str, Any]:
    """A search where the page would look first: the distribution's own store
    when one is set (webui.stores), else the OVOS release without a search and
    all of PyPI with one."""
    from ovos_webui import configio, pypi, stores
    if stores.configured():
        lang = configio.read_merged_config().get("lang") or ""
        return pypi.search(query=q, kind=kind, store=0, lang=lang, limit=120)
    return pypi.search(query=q, kind=kind, only_release=not q, limit=120)


def find(data: dict, r=None) -> dict[str, Any]:
    """Plugins to add (where()). Skills are on the Skills page."""
    q = str(data.get("search") or "").strip()[:100]
    try:
        found = where(q)
    except LookupError:
        return {"results": []}
    rows = [{"name": x["name"], "title": (x.get("store") or {}).get("name") or x["name"],
             "description": (x.get("store") or {}).get("description") or "",
             "kind": x.get("kind") or "", "installed": bool(x.get("installed")), "version": x.get("version") or ""}
            for x in found.get("results") or [] if x.get("kind") not in ("skill", None)]
    return {"results": rows[:80], "offline": bool(found.get("offline"))}


def _start(what: str, package: str, r) -> dict[str, Any]:
    from ovos_webui import described, installer
    package = installer.validate_package_name(package)
    try:
        job = getattr(installer.INSTALLER, what)(package, bus=r.bus() if r else None)
    except installer.InstallerBusy:
        raise ValueError("another install is still running") from None
    except installer.InstallerUnavailable as err:
        raise ValueError(str(err)) from None
    return described.job_answer(job)


def install(data: dict, r=None) -> dict[str, Any]:
    """Install a plugin: one recommended (its module) or found (its name)."""
    from ovos_webui import pypi
    pkg = str(data.get("module") or data.get("name") or "")
    kind = pypi.classify(pkg)
    if kind in (None, "skill"):
        raise ValueError("that is not a plugin; skills are on the Skills page")
    return _start("install", pkg, r)


def upgrade(data: dict, r=None) -> dict[str, Any]:
    """Upgrade an installed package to the newest of the channel."""
    return _start("upgrade", str(data.get("name") or ""), r)


def remove(data: dict, r=None) -> dict[str, Any]:
    """Remove an installed plugin."""
    from ovos_webui import pypi
    pkg = str(data.get("name") or "")
    if pypi.classify(pkg) in (None, "skill"):
        raise ValueError("that is not a plugin; skills are on the Skills page")
    return _start("uninstall", pkg, r)


def conflicts(_data: dict, r=None) -> dict[str, Any]:
    """``pip check``: whether the installed packages agree with each other."""
    from ovos_webui import updates
    found = updates.dependency_conflicts()
    lines = [str(c) for c in found.get("conflicts") or []] or ([found["error"]] if found.get("error") else [])
    return {"ok": bool(found.get("ok")), "bad": not found.get("ok"), "checking": bool(found.get("checking")),
            "lines": [{"line": ln[:300]} for ln in lines[:50]]}


def job(_data: dict, r=None) -> dict[str, Any]:
    """How the installer's job is going (the job block)."""
    from ovos_webui import described, installer
    return described.job_answer(installer.INSTALLER.latest())


ANSWERS = {
    "ovos.webui.plugins.updates": updates_,
    "ovos.webui.plugins.recheck": recheck,
    "ovos.webui.plugins.channel": channel,
    "ovos.webui.plugins.restart": restart,
    "ovos.webui.plugins.recommended": recommended,
    "ovos.webui.plugins.find": find,
    "ovos.webui.plugins.install": install,
    "ovos.webui.plugins.upgrade": upgrade,
    "ovos.webui.plugins.remove": remove,
    "ovos.webui.plugins.conflicts": conflicts,
    "ovos.webui.plugins.job": job,
}
