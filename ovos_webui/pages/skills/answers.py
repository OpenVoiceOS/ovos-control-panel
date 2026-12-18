"""The Skills page's answers (``ovos.webui.skills.…``), in the panel itself
(described.answer_here): the installed skills, turning one on or off, updating
and removing it, and finding more – the same functions and installer the page
has always used.
"""
from __future__ import annotations

import threading
from typing import Any

#: One sweep of PyPI for newer skills, started by the first list in the background
_SWEEP: dict[str, Any] = {"started": False}


def _blacklist() -> list[str]:
    from ovos_webui import configio
    return list(configio.user_or_merged(["skills", "blacklisted_skills"]) or [])


def _newer() -> dict[str, str]:
    """The skills with a newer version, from the cache only: the list answers
    at once, and the first list starts a sweep that the next one shows."""
    from ovos_webui import updates
    from ovos_webui.pypi import classify, installed_versions
    if not _SWEEP["started"]:
        _SWEEP["started"] = True
        threading.Thread(target=lambda: updates.check_updates(kind="skill"), daemon=True).start()
    try:
        found = updates._check_updates_locked(False, classify, installed_versions, cache_only=True, kind="skill")
    except Exception:  # noqa: BLE001 - no update info: the list still works
        return {}
    return {p["name"].lower(): p["latest"] for p in found.get("packages") or [] if p.get("outdated")}


def mine(data: dict, r=None) -> dict[str, Any]:
    """The installed skills: on or off, and a newer version if there is one."""
    from ovos_webui import capabilities
    off = set(_blacklist())
    newer = _newer()
    rows = []
    for s in capabilities.list_capabilities()["skills"]:
        on = not (s["skill_id"] and s["skill_id"] in off)
        pkg = s.get("package") or ""
        rows.append({"id": s["id"], "skill_id": s["skill_id"] or "", "name": s["name"],
                     "description": s.get("description") or "", "package": pkg,
                     "switchable": bool(s["skill_id"]), "enabled": on,
                     "latest": newer.get(pkg.lower(), "") if pkg else ""})
        # what the row's line says: on or off, and whether there is an update
        rows[-1]["state"] = ("on" if on else "off") + ("_new" if rows[-1]["latest"] else "")
    return {"skills": rows}


def enable(data: dict, r=None) -> dict[str, Any]:
    """Turn a skill on or off: the skills blacklist, as the page always did."""
    from ovos_webui import configio
    from ovos_webui.fsutils import validate_skill_id
    skill_id = validate_skill_id(str(data.get("id") or ""))
    on = bool(data.get("enabled"))

    def change(cfg):
        blacklist = list(configio.get_in(cfg, ["skills", "blacklisted_skills"]) or [])
        if on:
            blacklist = [s for s in blacklist if s != skill_id]
        elif skill_id not in blacklist:
            blacklist.append(skill_id)
        configio.set_in(cfg, ["skills", "blacklisted_skills"], blacklist)

    configio.mutate(change, bus=r.bus() if r else None)
    return {"skill_id": skill_id, "enabled": on}


def _package(data: dict, field: str = "key") -> str:
    from ovos_webui import installer
    return installer.validate_package_name(str(data.get(field) or ""))


def _start(what: str, package: str, r) -> dict[str, Any]:
    from ovos_webui import described, installer
    try:
        job = getattr(installer.INSTALLER, what)(package, bus=r.bus() if r else None)
    except installer.InstallerBusy:
        raise ValueError("another install is still running") from None
    except installer.InstallerUnavailable as err:
        raise ValueError(str(err)) from None
    return described.job_answer(job)


def update(data: dict, r=None) -> dict[str, Any]:
    """Update a skill's package to the newest of its channel."""
    from ovos_webui import capabilities
    pkg = {s["id"]: s.get("package") for s in capabilities.list_capabilities()["skills"]}.get(str(data.get("id")))
    if not pkg:
        raise ValueError("the package this skill comes from could not be found")
    return _start("upgrade", _package({"key": pkg}), r)


def remove(data: dict, r=None) -> dict[str, Any]:
    """Remove a skill's package; its settings stay."""
    from ovos_webui import capabilities
    pkg = {s["id"]: s.get("package") for s in capabilities.list_capabilities()["skills"]}.get(str(data.get("id")))
    if not pkg:
        raise ValueError("the package this skill comes from could not be found")
    return _start("uninstall", _package({"key": pkg}), r)


def find(data: dict, r=None) -> dict[str, Any]:
    """Skills to add: from the distribution's store when one is set, else
    without a search those in the OVOS release the device follows and with one
    everything on PyPI whose name has it. Installed ones are left out – they
    are in the list above."""
    from ovos_webui.pages.plugins.answers import where
    q = str(data.get("search") or "").strip()[:100]
    try:
        found = where(q, "skill")
    except LookupError:
        return {"results": []}
    rows = [{"name": x["name"], "title": (x.get("store") or {}).get("name") or x["name"],
             "description": (x.get("store") or {}).get("description") or "",
             "where": "store" if x.get("store") else ("release" if x.get("in_release") else "pypi")}
            for x in found.get("results") or [] if not x.get("installed")]
    return {"results": rows[:40], "offline": bool(found.get("offline"))}


def install(data: dict, r=None) -> dict[str, Any]:
    """Install a skill found above."""
    from ovos_webui import pypi
    pkg = _package(data, "name")
    if pypi.classify(pkg) != "skill":
        raise ValueError("that is not a skill")
    return _start("install", pkg, r)


def job(_data: dict, r=None) -> dict[str, Any]:
    """How the installer's job is going (the job block)."""
    from ovos_webui import described, installer
    return described.job_answer(installer.INSTALLER.latest())


ANSWERS = {
    "ovos.webui.skills.mine": mine,
    "ovos.webui.skills.enable": enable,
    "ovos.webui.skills.update": update,
    "ovos.webui.skills.remove": remove,
    "ovos.webui.skills.find": find,
    "ovos.webui.skills.install": install,
    "ovos.webui.skills.job": job,
}
