"""The pages of packages installed where the assistant runs, when the panel runs elsewhere.

The panel finds a page in the packages installed next to it. Run in a
container of its own, next to an ovos-core in another (a docker setup), it
sees none of the assistant's skills, so a skill brings no page however it was
installed. ``webui.pages.mirror: true`` keeps a copy of their pages here:

- every package in ``skills.list`` (the list ovos-core installs at start) at
  the panel's start, and
- every package ovos-core installs over the bus while the panel runs
  (``ovos.pip.install`` and ``ovos.skills.install`` answered ``.complete``),
  whoever asked: this panel, a voice command or a store,

are installed into a folder of the panel's own, without their dependencies.
Nothing in them runs here: the panel reads their ``controlpanel.json``, its
strings and pictures, and the page talks to the skill over the bus as
always. A package ovos-core removes (``ovos.pip.uninstall``,
``ovos.skills.uninstall``) is taken out of the folder again. The folder is on
``sys.path``, so a page comes and goes without a restart
(:meth:`ovos_webui.pages.Registry.refresh_if_changed`).

Only packages named the OVOS way (:func:`ovos_webui.pypi.classify`) are copied,
and none the panel already has of its own. It does nothing when the panel
shares its environment with the assistant (:func:`ovos_webui.pages.colocated`):
there the packages are here already.
"""
from __future__ import annotations

import queue
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any, Iterable

from ovos_utils.log import LOG

#: give up on one pip run after this long
PIP_TIMEOUT = 600


def _webui_pages() -> dict[str, Any]:
    try:
        from ovos_webui import configio
        found = configio.section("webui").get("pages") or {}
    except Exception:  # noqa: BLE001 - a broken config turns nothing on
        return {}
    return found if isinstance(found, dict) else {}


def wanted() -> bool:
    """Whether the configuration asks for a copy of the pages (``webui.pages.mirror``)."""
    return _webui_pages().get("mirror") is True


def enabled() -> bool:
    """Asked for, and the panel runs apart from the assistant."""
    if not wanted():
        return False
    from ovos_webui.pages import colocated
    return not colocated()


def folder() -> Path:
    """Where the copies go: the panel's own data folder, kept between starts."""
    from ovos_utils.xdg_utils import xdg_data_home
    return Path(xdg_data_home()) / "ovos-control-panel" / "pages"


def prepare() -> Path | None:
    """Put the folder on ``sys.path`` (last: the panel's own packages win),
    before the pages are read. None when the copy is not asked for."""
    if not enabled():
        return None
    where = folder()
    try:
        where.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        LOG.warning("pages of the assistant's packages: no folder %s: %s", where, e)
        return None
    if str(where) not in sys.path:
        sys.path.append(str(where))
    _refreshed()
    return where


# ── what there is ────────────────────────────────────────────────────────────
def _canon(name: str) -> str:
    from packaging.utils import canonicalize_name
    return canonicalize_name(name)


def _name_of(line: str) -> str | None:
    """The package a requirement names (``ovos-skill-foo>=1.0``), or None for
    anything else: a comment, an address, a path."""
    from packaging.requirements import InvalidRequirement, Requirement
    line = line.split("#", 1)[0].strip()
    if not line or line.startswith("-"):
        return None
    try:
        req = Requirement(line)
    except InvalidRequirement:
        return None
    return None if req.url else req.name


def listed() -> list[str]:
    """The packages in ``skills.list``, next to ``mycroft.conf``."""
    from ovos_config.locations import get_xdg_config_save_path
    path = Path(get_xdg_config_save_path()) / "skills.list"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    return [n for n in (_name_of(line) for line in lines) if n]


def copied(where: Path | None = None) -> dict[str, Path]:
    """The packages in the folder: canonical name -> their ``*.dist-info``."""
    from importlib import metadata
    where = where or folder()
    out: dict[str, Path] = {}
    for dist in metadata.distributions(path=[str(where)]):
        name = (dist.metadata.get("Name") or "").strip()
        info = getattr(dist, "_path", None)
        if name and info is not None:
            out[_canon(name)] = Path(info)
    return out


def _own(name: str, where: Path) -> bool:
    """Whether the panel has the package of its own, outside the folder."""
    from importlib import metadata
    paths = [p for p in sys.path if p != str(where)]
    canon = _canon(name)
    return any(_canon(d.metadata.get("Name") or "") == canon for d in metadata.distributions(path=paths))


def worth_copying(name: str, where: Path | None = None) -> bool:
    """An OVOS package (one that may bring a page) the panel has none of."""
    from ovos_webui.pypi import classify
    where = where or folder()
    try:
        from ovos_webui.installer import validate_package_name
        validate_package_name(name)
    except Exception:  # noqa: BLE001 - not a name pip should be given
        return False
    return classify(_canon(name)) is not None and not _own(name, where)


# ── copying and taking out ───────────────────────────────────────────────────
def _refreshed() -> None:
    from ovos_webui.installer import _clear_plugin_caches
    _clear_plugin_caches()


def _spec(name: str) -> str:
    """``name==<the release channel's latest>``, as the panel's installer asks for it."""
    from ovos_webui.installer import Installer
    return Installer._channel_spec(name)


def _pip(specs: list[str], where: Path) -> bool:
    argv = [sys.executable, "-m", "pip", "install", "--no-deps", "--upgrade", "--no-input",
            "--disable-pip-version-check", "--quiet", "--target", str(where), *specs]
    try:
        run = subprocess.run(argv, capture_output=True, text=True, timeout=PIP_TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        LOG.warning("pages of the assistant's packages: pip did not run: %s", e)
        return False
    if run.returncode != 0:
        LOG.warning("pages of the assistant's packages: pip failed for %s: %s",
                    " ".join(specs), (run.stderr or run.stdout).strip()[-500:])
    return run.returncode == 0


def copy(names: Iterable[str], where: Path | None = None) -> list[str]:
    """Copy these packages into the folder (all in one go, else one by one,
    so one that fails leaves the rest). Returns those copied."""
    where = where or folder()
    names = list(dict.fromkeys(n for n in names if worth_copying(n, where)))
    if not names:
        return []
    specs = [_spec(n) for n in names]
    done = names if _pip(specs, where) else [n for n, s in zip(names, specs) if _pip([s], where)]
    # pip --target leaves the scripts of a package in bin/, which nothing here runs
    shutil.rmtree(where / "bin", ignore_errors=True)
    _refreshed()
    if done:
        LOG.info("pages of the assistant's packages: copied %s", ", ".join(done))
    return done


def remove(name: str, where: Path | None = None) -> bool:
    """Take a package out of the folder: the files its RECORD lists, and its dist-info."""
    where = (where or folder()).resolve()
    info = copied(where).get(_canon(name))
    if info is None:
        return False
    try:
        record = (info / "RECORD").read_text(encoding="utf-8").splitlines()
    except OSError:
        record = []
    dirs = set()
    for line in record:
        rel = line.split(",", 1)[0].strip().strip('"')
        if not rel:
            continue
        path = (where / rel).resolve()
        if where not in path.parents:
            continue  # never outside the folder
        dirs.add(path.parent)
        try:
            path.unlink()
        except OSError:
            pass
    shutil.rmtree(info, ignore_errors=True)
    # the package's folders, now empty, deepest first
    for d in sorted(dirs, key=lambda p: len(p.parts), reverse=True):
        while d != where and where in d.parents:
            try:
                d.rmdir()
            except OSError:
                break
            d = d.parent
    _refreshed()
    LOG.info("pages of the assistant's packages: took out %s", name)
    return True


def _package_of_skill(skill: str, where: Path) -> str | None:
    """The copied package a skill id (or a package name) stands for."""
    from importlib import metadata
    from ovos_webui.skillinfo import SKILL_GROUPS
    have = copied(where)
    if _canon(skill) in have:
        return skill
    for dist in metadata.distributions(path=[str(where)]):
        try:
            if any(ep.group in SKILL_GROUPS and ep.name == skill for ep in dist.entry_points):
                return dist.metadata.get("Name")
        except Exception:  # noqa: BLE001 - broken metadata: not this one
            continue
    return None


def catch_up(where: Path | None = None) -> list[str]:
    """At the start: copy what ``skills.list`` names and the folder lacks, and
    bring the copies up to the release channel's latest."""
    where = where or folder()
    have = copied(where)
    todo = []
    for name in listed():
        info = have.get(_canon(name))
        if info is None:
            todo.append(name)
            continue
        version = info.name[:-len(".dist-info")].rsplit("-", 1)[-1]
        if _spec(name) not in (name, f"{name}=={version}"):
            todo.append(name)
    return copy(todo, where)


# ── following the bus ────────────────────────────────────────────────────────
class Mirror:
    """Follows ovos-core's installer on the bus and keeps the folder in step.

    ovos-core answers ``.complete`` without saying what it installed, so the
    packages asked for are kept until the answer comes (``.failed``: forgotten).
    The pip runs go one after another, on a thread of their own."""

    def __init__(self, bus, where: Path):
        self.bus = bus
        self.where = where
        self.asked: dict[str, set[str]] = {"install": set(), "uninstall": set()}
        self.lock = threading.Lock()
        self.jobs: queue.Queue = queue.Queue()
        self.thread = threading.Thread(target=self._work, name="pages-mirror", daemon=True)

    def start(self, catch_up_first: bool = True) -> "Mirror":
        if self.bus is not None:
            for topic, handler in self._handlers().items():
                self.bus.on(topic, handler)
        if catch_up_first:
            self.jobs.put(("catch_up", None))
        self.thread.start()
        return self

    def _handlers(self) -> dict[str, Any]:
        return {
            "ovos.pip.install": lambda m: self._asked("install", (m.data or {}).get("packages")),
            "ovos.skills.install": lambda m: self._asked("install", [(m.data or {}).get("url")]),
            "ovos.pip.uninstall": lambda m: self._asked("uninstall", (m.data or {}).get("packages")),
            "ovos.skills.uninstall": lambda m: self._asked("uninstall", [(m.data or {}).get("skill")]),
            "ovos.pip.install.complete": lambda m: self._answered("install", True),
            "ovos.skills.install.complete": lambda m: self._answered("install", True),
            "ovos.pip.install.failed": lambda m: self._answered("install", False),
            "ovos.skills.install.failed": lambda m: self._answered("install", False),
            "ovos.pip.uninstall.complete": lambda m: self._answered("uninstall", True),
            "ovos.skills.uninstall.complete": lambda m: self._answered("uninstall", True),
            "ovos.pip.uninstall.failed": lambda m: self._answered("uninstall", False),
            "ovos.skills.uninstall.failed": lambda m: self._answered("uninstall", False),
        }

    def _asked(self, action: str, packages: Any) -> None:
        if not isinstance(packages, list):
            return
        names = set()
        for p in packages:
            if not isinstance(p, str):
                continue
            # an install names requirements (a version, maybe); an uninstall a name or a skill id
            name = _name_of(p) if action == "install" else p.strip()
            if name:
                names.add(name)
        with self.lock:
            self.asked[action] |= names

    def _answered(self, action: str, ok: bool) -> None:
        with self.lock:
            names, self.asked[action] = self.asked[action], set()
        if ok and names:
            self.jobs.put((action, sorted(names)))

    def _work(self) -> None:
        while True:
            action, names = self.jobs.get()
            try:
                if action == "catch_up":
                    catch_up(self.where)
                elif action == "install":
                    copy(names, self.where)
                elif action == "uninstall":
                    for name in names:
                        package = _package_of_skill(name, self.where)
                        if package:
                            remove(package, self.where)
            except Exception as e:  # noqa: BLE001 - the copy is a nicety; the panel goes on
                LOG.warning("pages of the assistant's packages: %s failed: %s", action, e)
            finally:
                self.jobs.task_done()


def start(bus, where: Path | None) -> Mirror | None:
    """Start following the installer, when :func:`prepare` gave a folder."""
    if where is None:
        return None
    return Mirror(bus, where).start()
