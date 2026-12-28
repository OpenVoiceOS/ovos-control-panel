"""Find OVOS plugins on PyPI, and say which ones are installed.

PyPI has no search API any more. The only complete list is the simple index,
and it is about 45 MB. This module streams that index, keeps only the names
that look like OVOS packages (a few hundred), and writes that small list to the
cache. A search then runs against the cache and needs no network at all.

Details of one package come from the per-project JSON API, which is small.
"""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from ovos_utils.log import LOG

#: Single-flight for the PyPI index fetch. A request never blocks on it and
#: never triggers a second concurrent download: if a fetch is already running,
#: or one finished within _INDEX_MIN_GAP, the caller is served the cache.
_INDEX_LOCK = threading.Lock()
_INDEX_MIN_GAP = 30
_INDEX_LAST = 0.0

#: The public index, used when nothing else is configured.
DEFAULT_INDEX_BASE = "https://pypi.org"
SIMPLE_INDEX = "https://pypi.org/simple/"
PROJECT_JSON = "https://pypi.org/pypi/{name}/json"
USER_AGENT = "ovos-webui"


def _index_base() -> str:
    """The package index to read, as a base URL without a trailing slash.

    A self-hoster can point the device at their own mirror by setting
    ``webui.pypi_index`` in the configuration (for example a devpi or a private
    PyPI). Anything that is not an http(s) URL is ignored and the public index
    is used, so a bad value can never send a request somewhere unexpected.
    """
    try:
        from ovos_webui import configio
        base = configio.user_or_merged(["webui", "pypi_index"])
    except Exception:  # noqa: BLE001 - never let config reading break a fetch
        base = None
    if isinstance(base, str):
        base = base.strip()
        if base.startswith(("http://", "https://")):
            return base.rstrip("/")
    return DEFAULT_INDEX_BASE


def _simple_index_url() -> str:
    return _index_base() + "/simple/"


def _project_json_url(name: str) -> str:
    return _index_base() + "/pypi/" + urllib.parse.quote(name, safe="") + "/json"

#: How long a cached index stays usable, in seconds.
CACHE_TTL = 24 * 60 * 60

#: Stop reading the index after this many bytes. The index is about 45 MB.
MAX_INDEX_BYTES = 120 * 1024 * 1024

#: Give up on the network after this many seconds.
NETWORK_TIMEOUT = 30

#: The families of OVOS packages, and the plugin kind each one holds. The
#: order matters: the first pattern that matches decides the kind.
FAMILIES: list[tuple[str, str]] = [
    (r"^ovos-tts-plugin-[a-z0-9-]+$", "tts"),
    (r"^ovos-stt-plugin-[a-z0-9-]+$", "stt"),
    (r"^ovos-ww-plugin-[a-z0-9-]+$", "wake_word"),
    (r"^ovos-vad-plugin-[a-z0-9-]+$", "vad"),
    # the modern intent stack: ovos-adapt-pipeline-plugin, ovos-padatious-
    # pipeline-plugin, ovos-ocp-pipeline-plugin, ovos-common-query-pipeline-
    # plugin, ovos-ollama-intent-pipeline-plugin, ...
    (r"^ovos-[a-z0-9-]+-pipeline-plugin$", "pipeline"),
    (r"^ovos-(phal|PHAL)-plugin-[a-z0-9-]+$", "phal"),
    (r"^ovos-audio-transformer-plugin-[a-z0-9-]+$", "audio_transformer"),
    (r"^ovos-dialog-transformer-plugin-[a-z0-9-]+$", "dialog_transformer"),
    (r"^ovos-utterance-transformer-plugin-[a-z0-9-]+$", "utterance_transformer"),
    (r"^ovos-solver-[a-z0-9-]+-plugin$", "solver"),
    (r"^ovos-solver-plugin-[a-z0-9-]+$", "solver"),
    # second convention: ovos-ddg-solver-plugin
    (r"^ovos-[a-z0-9-]+-solver-plugin$", "solver"),
    (r"^ovos-translate-plugin-[a-z0-9-]+$", "translate"),
    # second convention: ovos-google-translate-plugin, ovos-gguf-translate-plugin
    (r"^ovos-[a-z0-9-]+-translate-plugin$", "translate"),
    (r"^ovos-lang-detect-plugin-[a-z0-9-]+$", "lang_detect"),
    # second convention: ovos-lang-detector-classics-plugin, -fasttext-plugin
    (r"^ovos-lang-detector-[a-z0-9-]+-plugin$", "lang_detect"),
    (r"^ovos-persona-[a-z0-9-]+$", "persona"),
    (r"^ovos-media-plugin-[a-z0-9-]+$", "media"),
    # OCP's MediaProviders (opm.media.provider): ovos-media-provider-pyradios,
    # -somafm, -news, -youtube, ... They replace the OCP search skills and
    # are loaded by ovos-ocp-pipeline-plugin, inside ovos-core, so like
    # pipeline stages they are installed with the broadcast topic.
    (r"^ovos-media-provider-[a-z0-9-]+$", "media_provider"),
    (r"^ovos-gui-plugin-[a-z0-9-]+$", "gui"),
    # the home brands (ovos-home-plugin-dirigera, -hue, -shelly,
    # -homeassistant, ...) and calendar sources (ovos-calendar-plugin-ics,
    # -sync) are loaded by their manager PHAL plugins (ovos-PHAL-plugin-home,
    # ovos-PHAL-plugin-calendar), so they install into PHAL's environment
    (r"^ovos-home-plugin-[a-z0-9-]+$", "home"),
    (r"^ovos-calendar-plugin-[a-z0-9-]+$", "calendar"),
    # where the listener reads audio from: -alsa, -pyaudio, -sounddevice, ...
    (r"^ovos-microphone-plugin-[a-z0-9-]+$", "microphone"),
    # the panel's own extension pages (ovos-control-panel-mark1, -media,
    # -network): they are loaded by the panel, so they must land where it
    # runs, and the panel needs a restart to show them
    (r"^ovos-control-panel-[a-z0-9-]+$", "panel_page"),
    # ovos-skill-adventure's adventures (entry point ovos.adventure):
    # ovos-adventure-plugin-sunken-ship, -night-watch, ... They are data that
    # skill reads in ovos-core, so like skills they are installed with the
    # broadcast topic; the skill finds a new one when the install completes
    (r"^ovos-adventure-plugin-[a-z0-9-]+$", "adventure"),
    # ovos-skill-tv's channels (entry point ovos.tv.provider):
    # ovos-tv-provider-archive, -public, ... The skill reads them in ovos-core
    # and finds a new one when the install completes, so they go the same way
    (r"^ovos-tv-provider-[a-z0-9-]+$", "tv_provider"),
    # ovos-media-provider-radio's stations (entry point ovos.radio.provider):
    # ovos-radio-provider-dr, -kexp, ... The media provider reads them in
    # ovos-core and finds a new one the same way
    (r"^ovos-radio-provider-[a-z0-9-]+$", "radio_provider"),
    (r"^ovos-skill-[a-z0-9-]+$", "skill"),
    # skills published by others under their own convention, which load in
    # ovos-core like any other: skill-homeassistant, skill-easter-eggs,
    # skill-monster-scanner (OscillateLabs). Neon skills are left out on
    # purpose: most pin old ovos packages and would downgrade the device.
    (r"^skill-[a-z0-9-]+$", "skill"),
]

_COMPILED = [(re.compile(pattern, re.IGNORECASE), kind) for pattern, kind in FAMILIES]

#: Matches a name inside an anchor of the simple index.
_HREF = re.compile(rb">([^<>]+)</a>")


def classify(name: str) -> str | None:
    """Return the plugin kind of ``name``, or ``None`` when it is not one."""
    for pattern, kind in _COMPILED:
        # fullmatch, not match: in Python ``$`` also matches just before a
        # trailing newline, and ``match`` never anchors the end — so
        # ``pattern.match("ovos-skill-foo\n")`` would wrongly succeed. fullmatch
        # requires the whole string to be consumed, rejecting the trailing \n.
        if pattern.fullmatch(name):
            return kind
    return None


def cache_path() -> Path:
    """Return the file that holds the cached package list."""
    from ovos_config.locations import get_xdg_cache_save_path

    return Path(get_xdg_cache_save_path()) / "webui-pypi-index.json"


#: How long checking the ``skill-*`` names may take in one index update.
SKILL_CHECK_BUDGET = 60
#: Parallel PyPI requests while checking them.
SKILL_CHECK_WORKERS = 8


def _skill_check_path() -> Path:
    return cache_path().parent / "webui-skill-check.json"


def _needs_skill_check(name: str) -> bool:
    """Names in the skill family that the name alone does not vouch for.

    ``ovos-skill-*`` is the OVOS convention. Most packages called ``skill-*``
    on PyPI are not OpenVoiceOS skills at all, so those are checked.
    """
    return classify(name) == "skill" and not name.lower().startswith("ovos-skill-")


def check_skill_names(names: list[str]) -> set[str]:
    """Return the names that are *not* OpenVoiceOS skills.

    A real skill depends on OVOS, Neon or Mycroft packages; that is read from
    PyPI's JSON, one small request per name, and remembered, so only new names
    are looked up. A name that could not be checked is kept.
    """
    import concurrent.futures
    from ovos_webui.skillinfo import is_ovos_skill_listing

    path = _skill_check_path()
    try:
        known = json.loads(path.read_text(encoding="utf-8"))
        known = known if isinstance(known, dict) else {}
    except (OSError, json.JSONDecodeError):
        known = {}
    todo = [n for n in names if _needs_skill_check(n) and n.lower() not in known]

    def one(name: str) -> tuple[str, bool | None]:
        try:
            with _open(_project_json_url(name)) as response:
                return name, is_ovos_skill_listing(json.loads(response.read(4 * 1024 * 1024)))
        except (urllib.error.URLError, OSError, TimeoutError, ValueError):
            return name, None

    if todo:
        pool = concurrent.futures.ThreadPoolExecutor(SKILL_CHECK_WORKERS)
        try:
            for future in concurrent.futures.as_completed(
                    [pool.submit(one, n) for n in todo], timeout=SKILL_CHECK_BUDGET):
                name, ok = future.result()
                if ok is not None:
                    known[name.lower()] = ok
        except concurrent.futures.TimeoutError:
            LOG.info("checking the skill names took too long; the rest is checked next time")
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
        try:
            from ovos_webui.fsutils import atomic_write
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write(path, json.dumps(known), backup=False)
        except OSError:
            pass
    return {n for n in names if known.get(n.lower()) is False}


def read_cache() -> dict[str, Any] | None:
    """Return the cached index, or ``None`` when there is none."""
    path = cache_path()
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict) or "packages" not in data:
        return None
    return data


def cache_age(data: dict[str, Any] | None) -> float | None:
    """Return the age of ``data`` in seconds, or ``None``."""
    if not data or not data.get("fetched"):
        return None
    return max(0.0, time.time() - float(data["fetched"]))


def _open(url: str, headers: dict[str, str] | None = None):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    return urllib.request.urlopen(request, timeout=NETWORK_TIMEOUT)  # noqa: S310 - https only


def fetch_index() -> dict[str, Any]:
    """Stream the PyPI simple index and keep only the OVOS names.

    The index is read in chunks, so the whole 45 MB is never held in memory.
    """
    packages: dict[str, str] = {}
    read = 0
    tail = b""
    with _open(_simple_index_url()) as response:
        while True:
            chunk = response.read(1 << 16)
            if not chunk:
                break
            read += len(chunk)
            if read > MAX_INDEX_BYTES:
                raise OSError("the package index is larger than expected")
            buf = tail + chunk
            # Keep the last partial line for the next round.
            cut = buf.rfind(b"\n")
            if cut == -1:
                tail = buf
                continue
            tail = buf[cut + 1:]
            for match in _HREF.finditer(buf[:cut]):
                name = match.group(1).decode("utf-8", errors="replace").strip()
                kind = classify(name)
                if kind:
                    packages[name] = kind
    for match in _HREF.finditer(tail):
        name = match.group(1).decode("utf-8", errors="replace").strip()
        kind = classify(name)
        if kind:
            packages[name] = kind
    for name in check_skill_names(list(packages)):
        packages.pop(name, None)
    data = {"fetched": time.time(), "packages": packages, "skills_checked": True}
    path = cache_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    from ovos_webui.fsutils import atomic_write
    atomic_write(path, json.dumps(data), backup=False)
    return data


def index(refresh: bool = False) -> dict[str, Any]:
    """Return the package index, from the cache when it is fresh enough.

    A live fetch is single-flighted and rate-limited so a burst of
    ``refresh=true`` requests cannot each start a multi-megabyte PyPI download
    or park a request thread: if another fetch holds the lock, or one ran in
    the last _INDEX_MIN_GAP seconds, the caller falls back to the cache.
    """
    global _INDEX_LAST
    data = read_cache()
    age = cache_age(data)
    # An index cached before the skill names were checked is refreshed, so the
    # packages that only borrow the name drop out of the list.
    if (not refresh and data is not None and age is not None and age < CACHE_TTL
            and data.get("skills_checked")):
        return data
    # Do not block a request thread waiting for someone else's fetch, and do
    # not re-fetch if one just completed — serve the cache instead.
    if not _INDEX_LOCK.acquire(blocking=False):
        return _stale_or_empty(data, "a package-index update is already running")
    try:
        # Rate-limit every attempt, not just successful ones and not only when
        # a cache exists: stamp the time before fetching, so a failing or
        # cache-less device cannot be driven into back-to-back downloads.
        if time.time() - _INDEX_LAST < _INDEX_MIN_GAP:
            return _stale_or_empty(data, "the package index was updated moments ago")
        _INDEX_LAST = time.time()
        return fetch_index()
    except (urllib.error.URLError, OSError, TimeoutError) as err:
        LOG.warning(f"could not read the package index from PyPI: {err}")
        return _stale_or_empty(data, str(err))
    finally:
        _INDEX_LOCK.release()


def _stale_or_empty(data: dict[str, Any] | None, error: str) -> dict[str, Any]:
    """Return the cache marked stale, or an empty offline index."""
    if data is not None:
        data = dict(data)
        data["stale"] = True
        data["error"] = error
        return data
    return {"fetched": None, "packages": {}, "error": error, "offline": True}


#: A full ``distributions()`` walk of site-packages costs tens of ms and several
#: handlers call ``installed_versions()`` more than once per request. Cache it
#: briefly — the installed set only changes on an install, which prompts a
#: service restart anyway.
_INSTALLED_CACHE: dict[str, Any] = {"ts": 0.0, "val": None}
_INSTALLED_TTL = 15.0


def invalidate_installed_cache() -> None:
    """Drop the installed-packages snapshot so the next read is fresh.

    Called after an install/uninstall so a just-changed package is reflected
    right away instead of waiting out the TTL.
    """
    _INSTALLED_CACHE["val"] = None
    _INSTALLED_CACHE["ts"] = 0.0
    # what an install would change depends on what is installed
    from ovos_webui import installcheck
    installcheck.forget()
_INSTALLED_LOCK = threading.Lock()


def installed_versions() -> dict[str, str]:
    """Return the installed distribution names and versions, lowercased."""
    import time
    from importlib.metadata import distributions

    def _fresh(now: float) -> bool:
        cached = _INSTALLED_CACHE["val"]
        return cached is not None and now - _INSTALLED_CACHE["ts"] <= _INSTALLED_TTL

    now = time.monotonic()
    if _fresh(now):
        return _INSTALLED_CACHE["val"]

    # Serialise the fill so a burst of concurrent first-requests does not each
    # walk site-packages; the double-check inside the lock means only one thread
    # does the scan and the rest reuse its result.
    with _INSTALLED_LOCK:
        now = time.monotonic()
        if _fresh(now):
            return _INSTALLED_CACHE["val"]
        out: dict[str, str] = {}
        for dist in distributions():
            try:
                name = dist.metadata["Name"]
            except (KeyError, TypeError):  # pragma: no cover - broken metadata
                continue
            if name:
                out[name.lower().replace("_", "-")] = dist.version or "unknown"
        _INSTALLED_CACHE["val"] = out
        _INSTALLED_CACHE["ts"] = now
        return out


def _installed_skill(name: str) -> bool:
    """An installed package from the skill family that really is a skill."""
    from importlib import metadata
    from ovos_webui.skillinfo import installed_is_ovos_skill

    try:
        return installed_is_ovos_skill(metadata.distribution(name))
    except metadata.PackageNotFoundError:
        return False


def search(query: str = "", kind: str = "", refresh: bool = False,
           limit: int = 200, only_release: bool = False, store: int | None = None,
           lang: str = "") -> dict[str, Any]:
    """Return the packages that match ``query`` and ``kind``.

    Installed packages are listed first, so a user sees what they already have
    before what they could add, then those in the OVOS release the device
    follows (:mod:`ovos_webui.release`). Each says ``in_release``: true, false,
    or None when the release could not be read. ``only_release`` leaves out
    what is not in it; installed packages are always listed.

    ``store`` searches one of the stores set on the Control panel page
    (:mod:`ovos_webui.stores`, by its place in the list) instead of PyPI: only
    what that store lists, with its texts in ``lang``.
    """
    if store is not None:
        return _search_store(query, kind, refresh, limit, store, lang)
    from packaging.utils import canonicalize_name

    from ovos_webui import release
    rel = release.packages(refresh=refresh)
    held = rel["packages"]
    data = index(refresh=refresh)
    packages: dict[str, str] = data.get("packages") or {}
    have = installed_versions()

    # A package installed from git or from a local path may not be on PyPI.
    # It is still real, so add it to the list.
    merged = dict(packages)
    for name in have:
        found = classify(name)
        if found and name not in merged:
            if found == "skill" and _needs_skill_check(name) and not _installed_skill(name):
                continue
            merged[name] = found

    query = (query or "").strip().lower()
    results = []
    for name, found in merged.items():
        if kind and found != kind:
            continue
        if query and query not in name.lower():
            continue
        installed = name.lower() in have
        in_release = None if held is None else canonicalize_name(name) in held
        if only_release and in_release is False and not installed:
            continue
        results.append({
            "name": name,
            "kind": found,
            "installed": installed,
            "version": have.get(name.lower()),
            "in_release": in_release,
        })
    results.sort(key=lambda r: (not r["installed"], r["in_release"] is not True, r["name"]))
    return {
        "results": results[:limit],
        "total": len(results),
        "kinds": sorted({k for _, k in merged.items()}),
        "cache_age": cache_age(data),
        "stale": bool(data.get("stale")),
        "offline": bool(data.get("offline")),
        "error": data.get("error"),
        "release": {"name": rel["name"], "source": rel["source"], "known": held is not None},
    }


def _search_store(query: str, kind: str, refresh: bool, limit: int, n: int,
                  lang: str) -> dict[str, Any]:
    from packaging.utils import canonicalize_name

    from ovos_webui import release, stores
    chosen = stores.configured()
    if not 0 <= n < len(chosen):
        raise LookupError("there is no such store")
    found, error = stores.packages(chosen[n]["url"], refresh=refresh, device=chosen[n].get("device", ""))
    rel = release.packages(refresh=refresh)
    held = rel["packages"]
    have = installed_versions()
    query = (query or "").strip().lower()
    results = []
    for entry in found or []:
        if kind and entry["kind"] != kind:
            continue
        words = stores.text(entry, lang)
        hay = " ".join([entry["package"], words["name"], words["description"]]).lower()
        if query and query not in hay:
            continue
        name = entry["package"]
        results.append({
            "name": name,
            "kind": entry["kind"],
            "installed": name in have,
            "version": have.get(name),
            "in_release": None if held is None else canonicalize_name(name) in held,
            "store": {"name": words["name"], "description": words["description"],
                      "examples": words["examples"], "works": entry.get("works")},
        })
    results.sort(key=lambda r: (not r["installed"], r["name"]))
    return {
        "results": results[:limit],
        "total": len(results),
        "kinds": sorted({e["kind"] for e in found or []}),
        "cache_age": None,
        "stale": bool(error and found is not None),
        "offline": found is None,
        "error": error,
        "release": {"name": rel["name"], "source": rel["source"], "known": held is not None},
        "from_store": {"name": chosen[n]["name"], "url": chosen[n]["url"]},
    }


def details(name: str) -> dict[str, Any]:
    """Return the PyPI description of one package.

    Raises ``LookupError`` when PyPI does not know the name. The installer uses
    this as the check that a name is real before it installs anything.
    """
    from ovos_webui.installer import validate_package_name

    validate_package_name(name)
    url = _project_json_url(name)
    try:
        with _open(url) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        if err.code == 404:
            raise LookupError(f"PyPI does not have a package called {name}") from err
        raise
    info = body.get("info") or {}
    return {
        "name": info.get("name") or name,
        "version": info.get("version"),
        "summary": info.get("summary"),
        "home_page": info.get("home_page") or (info.get("project_urls") or {}).get("Homepage"),
        "license": info.get("license"),
        "requires_python": info.get("requires_python"),
        "kind": classify(name),
    }

