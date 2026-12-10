"""Check installed OVOS packages against PyPI and surface conflicts.

Three concerns live here, all read-only towards the system:

* :func:`check_updates` compares every installed ``ovos-*`` distribution with
  the newest release on PyPI and reports which ones are behind.
* :func:`release_channel` / :func:`set_release_channel` read and write the
  ``webui.release_channel`` key of the user configuration. ``stable`` follows
  released versions; ``alpha`` also follows pre-releases (OVOS publishes an
  alpha for every merge, so this is the "get fixes now" channel).
* :func:`installer_follows` says whether the device's own installer
  (``skills.installer`` in the configuration, read by ovos-core and the other
  services) installs against the same channel; setting the channel sets it.
* :func:`dependency_conflicts` runs ``pip check`` — an argument vector with no
  user input in it at all — and returns what pip reports.

The PyPI answers are cached on disk so the Plugins page stays fast and a
broken network never blocks the UI.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
from typing import Any

from ovos_utils.log import LOG

CHANNELS = ("stable", "alpha")
_RELEASES = "https://raw.githubusercontent.com/OpenVoiceOS/ovos-releases/refs/heads/main/"
#: The constraints file the device's installer uses for each channel. With
#: none configured it uses the stable one, the same as ovos-core.
CHANNEL_CONSTRAINTS = {c: f"{_RELEASES}constraints-{c}.txt" for c in CHANNELS}
#: A constraints setting the channel may replace: none, or one of the files
#: above (also spelled without ``refs/heads``). Anything else -- the testing
#: file, a local file -- was chosen by hand and is left alone.
_CHANNEL_FILE_RE = re.compile(
    r"^https://raw\.githubusercontent\.com/OpenVoiceOS/ovos-releases/"
    r"(?:refs/heads/)?main/constraints-(stable|alpha)\.txt$")

#: How long a fetched latest-version answer stays fresh, in seconds. A day:
#: an update can wait that long, and "Check now" asks at once.
CACHE_TTL = 24 * 3600

#: pip check is quick; anything longer than this means something is wrong.
PIP_CHECK_TIMEOUT = 60

#: How long a pip-check result is reused, so a caller cannot make the device
#: spawn a process per request.
CONFLICTS_TTL = 30

#: One lock per expensive operation, so concurrent requests share one run
#: instead of each starting its own subprocess or PyPI sweep.
_CHECK_LOCK = threading.Lock()
_CONFLICTS_LOCK = threading.Lock()
_CONFLICTS_CACHE: dict[str, Any] = {}
_MAX_PROJECT_JSON = 4 * 1024 * 1024

#: The shortest gap between two real PyPI sweeps. A burst of refresh=true
#: requests collapses to one sweep; the rest read the cache the first filled.
_MIN_SWEEP_GAP = 20
_LAST_SWEEP = 0.0

_PRE = re.compile(r"(a|b|rc|dev)", re.IGNORECASE)


def _cache_path():
    from ovos_webui.pypi import cache_path

    return cache_path().parent / "ovos-webui-latest.json"


def _read_cache() -> dict[str, Any]:
    try:
        return json.loads(_cache_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write_cache(data: dict[str, Any]) -> None:
    path = _cache_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        from ovos_webui.fsutils import atomic_write
        atomic_write(path, json.dumps(data), backup=False)
    except OSError as err:  # pragma: no cover - disk trouble
        LOG.warning(f"could not write the update cache: {err}")


def _version_key(version: str):
    """Order versions well enough to pick the newest.

    Uses ``packaging`` when it is available and falls back to a numeric split.
    """
    try:
        from packaging.version import InvalidVersion, Version

        try:
            return Version(version)
        except InvalidVersion:
            return Version("0")
    except ImportError:  # pragma: no cover - packaging ships with pip
        return tuple(int(p) if p.isdigit() else 0 for p in re.split(r"[.+-]", version))


#: PyPI's simple index for one project, as JSON (PEP 691): the versions and
#: their files and nothing else, so much smaller than the project's JSON page
SIMPLE_JSON = "https://pypi.org/simple/{name}/"
_SIMPLE_JSON_TYPE = "application/vnd.pypi.simple.v1+json"


def _released(body: dict[str, Any]) -> list[str]:
    """The versions in a simple-index answer that have a file not yanked."""
    from packaging.utils import InvalidSdistFilename, InvalidWheelFilename
    from packaging.utils import parse_sdist_filename, parse_wheel_filename
    out = set()
    for f in body.get("files") or ():
        name = str(f.get("filename") or "")
        if f.get("yanked"):
            continue
        try:
            version = (parse_wheel_filename(name)[1] if name.endswith(".whl")
                       else parse_sdist_filename(name)[1])
        except (InvalidWheelFilename, InvalidSdistFilename, ValueError):
            continue
        out.add(str(version))
    return list(out)


def latest_versions(name: str, etag: str | None = None) -> dict[str, str | None] | None:
    """Return the newest stable and newest overall release of ``name``, and
    the answer's ``etag``. Asked with the ``etag`` of an earlier answer, it
    returns None when PyPI says nothing has changed since."""
    from ovos_webui.installer import validate_package_name
    from ovos_webui.pypi import _open

    validate_package_name(name)
    headers = {"Accept": _SIMPLE_JSON_TYPE}
    if etag:
        headers["If-None-Match"] = etag
    url = SIMPLE_JSON.format(name=urllib.parse.quote(name.lower(), safe=""))
    try:
        with _open(url, headers) as response:
            raw = response.read(_MAX_PROJECT_JSON + 1)
            new_etag = getattr(response, "headers", {}).get("ETag")
    except urllib.error.HTTPError as err:
        if err.code == 304:
            return None
        raise
    if len(raw) > _MAX_PROJECT_JSON:
        raise OSError("the PyPI response is larger than expected")
    releases = _released(json.loads(raw.decode("utf-8")))
    releases.sort(key=_version_key)
    stable = [v for v in releases if not _PRE.search(v)]
    return {"stable": stable[-1] if stable else None,
            "alpha": releases[-1] if releases else None, "etag": new_etag}


def check_updates(refresh: bool = False, kind: str = "") -> dict[str, Any]:
    """Compare the installed OVOS packages with PyPI; with ``kind`` (``skill``,
    ``plugin`` …) only those of that kind, so a page about skills asks PyPI
    about skills only.

    Never raises for a single unreachable package — an unreachable PyPI just
    yields ``latest: null`` for the names that could not be checked.
    """
    from ovos_webui.pypi import classify, installed_versions

    # One sweep at a time, and no more often than _MIN_SWEEP_GAP. The lock is
    # taken without blocking: a request thread never parks waiting for someone
    # else's PyPI sweep (that would let concurrent GETs exhaust the worker
    # pool). If a sweep is already running, serve the cache as-is.
    global _LAST_SWEEP
    if not _CHECK_LOCK.acquire(blocking=False):
        # A sweep is already running; report from the cache with no network.
        return _check_updates_locked(False, classify, installed_versions,
                                     cache_only=True, kind=kind)
    try:
        if refresh and time.time() - _LAST_SWEEP < _MIN_SWEEP_GAP:
            refresh = False
        result = _check_updates_locked(refresh, classify, installed_versions, kind=kind)
        if refresh:
            _LAST_SWEEP = time.time()
        return result
    finally:
        _CHECK_LOCK.release()


def _check_updates_locked(refresh, classify, installed_versions,
                          cache_only=False, kind="") -> dict[str, Any]:
    channel = release_channel()
    cache = _read_cache()
    now = time.time()
    packages = []
    offline = False
    dirty = False
    for name, installed in sorted(installed_versions().items()):
        found_kind = classify(name)
        if not found_kind or (kind and found_kind != kind):
            continue
        entry = cache.get(name) or {}
        if not cache_only and (refresh or now - entry.get("fetched", 0) > CACHE_TTL):
            try:
                # asked with the last answer's ETag: when nothing changed,
                # PyPI answers 304 with no body and the cached answer stands
                etag = entry.get("etag") if entry.get("alpha") else None
                found = latest_versions(name, etag) if etag else latest_versions(name)
                entry = dict(entry, fetched=now) if found is None else {"fetched": now, **found}
                cache[name] = entry
                dirty = True
            except (OSError, ValueError, urllib.error.URLError, LookupError):
                offline = True
        latest = entry.get(channel) or entry.get("stable")
        outdated = bool(
            latest and installed != "unknown"
            and _version_key(latest) > _version_key(installed))
        packages.append({"name": name, "installed": installed,
                         "latest": latest, "outdated": outdated})
    if dirty:
        _write_cache(cache)
    checked = max((cache.get(p["name"], {}).get("fetched", 0)
                   for p in packages), default=0) or None
    return {"channel": channel, "offline": offline, "packages": packages,
            "checked": checked,
            "outdated": sum(1 for p in packages if p["outdated"])}


def release_channel() -> str:
    """Return the configured release channel, ``stable`` by default."""
    from ovos_webui import configio

    value = configio.user_or_merged(["webui", "release_channel"])
    return value if value in CHANNELS else "stable"


def installer_follows(channel: str | None = None) -> dict[str, Any]:
    """Say whether the device's installer installs against ``channel``.

    ``follows`` is true when its constraints file and its ``allow_alphas``
    match the channel. ``custom`` names a constraints file chosen by hand,
    which the channel does not replace.
    """
    from ovos_webui import configio

    channel = channel or release_channel()
    constraints = configio.user_or_merged(["skills", "installer", "constraints"]) or ""
    alphas = bool(configio.user_or_merged(["skills", "installer", "allow_alphas"]))
    if not isinstance(constraints, str):
        constraints = ""
    found = _CHANNEL_FILE_RE.match(constraints) if constraints else None
    if constraints and not found:
        return {"follows": False, "custom": constraints}
    current = found.group(1) if found else "stable"
    return {"follows": current == channel and alphas == (channel == "alpha"),
            "custom": None}


def set_release_channel(channel: str, bus=None) -> dict[str, Any]:
    """Write the release channel into the user configuration layer.

    The device's installer is set to the same channel in the same write --
    its constraints file and whether it takes pre-releases -- unless it uses
    a constraints file chosen by hand. The services read that setting when
    they start, so ``restart`` says whether they need a restart to use it.

    The restart is only needed until the installers read the setting when
    they install (OpenVoiceOS/ovos-core#1032 and OpenVoiceOS/ovos-utils#473).
    Once released, ``restart`` can be dropped for versions that have them.
    """
    from ovos_webui import configio

    if channel not in CHANNELS:
        raise ValueError(f"the channel must be one of {', '.join(CHANNELS)}")
    before = installer_follows(channel)

    def change(data):
        configio.set_in(data, ["webui", "release_channel"], channel)
        if not before["custom"] and not before["follows"]:
            configio.set_in(data, ["skills", "installer", "constraints"],
                            CHANNEL_CONSTRAINTS[channel])
            configio.set_in(data, ["skills", "installer", "allow_alphas"],
                            channel == "alpha")

    result = configio.mutate(change, bus=bus)
    result["channel"] = channel
    result["installer"] = installer_follows(channel)
    result["restart"] = not before["custom"] and not before["follows"]
    if result["restart"]:
        from ovos_webui import installcheck
        installcheck.forget()
    return result


def dependency_conflicts() -> dict[str, Any]:
    """Run ``pip check`` and report what it prints.

    The argument vector is a constant — no request data reaches it — and there
    is no shell. pip exits non-zero when it finds a conflict, so the exit code
    is the signal, not an error.
    """
    now = time.time()
    cached = _CONFLICTS_CACHE.get("result")
    if cached and now - _CONFLICTS_CACHE.get("at", 0) < CONFLICTS_TTL:
        return cached
    # Never park a request thread on a running pip check: if another request
    # holds the lock, return the last result (or a "checking" placeholder), so
    # concurrent GETs cannot exhaust the worker pool.
    if not _CONFLICTS_LOCK.acquire(blocking=False):
        return cached or {"ok": True, "conflicts": [], "checking": True}
    try:
        cached = _CONFLICTS_CACHE.get("result")
        if cached and time.time() - _CONFLICTS_CACHE.get("at", 0) < CONFLICTS_TTL:
            return cached
        result = _run_pip_check()
        _CONFLICTS_CACHE.update({"result": result, "at": time.time()})
        return result
    finally:
        _CONFLICTS_LOCK.release()


def _run_pip_check() -> dict[str, Any]:
    argv = [sys.executable, "-m", "pip", "check", "--no-input",
            "--disable-pip-version-check"]
    try:
        proc = subprocess.run(  # noqa: S603 - constant argv, no shell
            argv, capture_output=True, text=True, shell=False,
            stdin=subprocess.DEVNULL, timeout=PIP_CHECK_TIMEOUT)
    except subprocess.TimeoutExpired:
        return {"ok": False, "conflicts": [],
                "error": f"pip check took longer than {PIP_CHECK_TIMEOUT} seconds"}
    if proc.returncode == 0:
        return {"ok": True, "conflicts": []}
    # pip prints conflicts on stdout; a broken environment (no pip at all)
    # complains on stderr instead. Report whichever it said.
    lines = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
    if not lines:
        lines = [ln.strip() for ln in (proc.stderr or "").splitlines() if ln.strip()]
    if any("No module named pip" in ln for ln in lines):
        return {"ok": False, "conflicts": [],
                "error": "pip is not available in this environment, "
                         "so nothing could be checked"}
    return {"ok": False, "conflicts": lines}
