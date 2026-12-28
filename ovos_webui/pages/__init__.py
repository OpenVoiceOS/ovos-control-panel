"""The page registry: every page in the menu, wherever it comes from.

A skill or plugin describes its page in a ``controlpanel.json`` (see
:mod:`ovos_webui.described`); the panel draws it, and may bring one for a
package that has none. The panel's own pages are Python modules in this
package (:data:`BUILTIN`). A **panel extension** -- a package written only
to add a richer page to this panel, as the Mark-1 editors -- registers a
Python page under the ``opm.control_panel.page`` entry point group.

:func:`load` reads them once and returns a :class:`Registry`: the pages
that loaded, the menu groups, and the problems with the ones that did not. A
broken page is left out and named; it never stops the panel from starting.
"""
from __future__ import annotations

import base64
import functools
import importlib
import json
import logging
import os
import re
import stat
import sys
from dataclasses import dataclass, field
from pathlib import Path
from importlib import metadata, resources
from typing import Any, Callable

from ovos_webui import described

LOG = logging.getLogger(__name__)

#: Where a panel extension registers its Python pages.
ENTRY_POINT = "opm.control_panel.page"

#: The versions of the page contract this panel can load.
API_VERSIONS = frozenset({1})

#: The panel's own groups. Pages may add groups of their own.
GROUPS: tuple[dict[str, Any], ...] = (
    # the panel's own everyday pages; a page from another package is never put here
    # by itself (DEFAULT_GROUP), only by the configuration (webui.pages.move)
    {"id": "everyday", "key": "nav.group.everyday", "label": "Everyday", "order": 0, "level": "everyday"},
    # what the device reads and plays for you, and the music you make with it
    {"id": "library", "key": "nav.group.library", "label": "Library", "order": 5, "level": "everyday"},
    {"id": "music", "key": "nav.group.music", "label": "Music", "order": 6, "level": "everyday"},
    # games and adventures, teachers and practice, and the home around the device
    {"id": "games", "key": "nav.group.games", "label": "Games", "order": 7, "level": "everyday"},
    {"id": "learning", "key": "nav.group.learning", "label": "Learning", "order": 8, "level": "everyday"},
    {"id": "home", "key": "nav.group.home", "label": "Home", "order": 9, "level": "everyday"},
    {"id": "voice", "key": "nav.group.voice", "label": "Voice", "order": 10, "level": "advanced"},
    {"id": "understanding", "key": "nav.group.understanding", "label": "Understanding", "order": 20,
     "level": "advanced"},
    {"id": "device", "key": "nav.group.device", "label": "Device", "order": 30, "level": "advanced"},
    {"id": "screen", "key": "nav.group.screen", "label": "Screen", "order": 40, "level": "everyday"},
    {"id": "maintenance", "key": "nav.group.maintenance", "label": "Maintenance", "order": 50,
     "level": "advanced"},
    # every other page a skill or plugin brings, last of the everyday rows
    {"id": "more", "key": "nav.group.more", "label": "More skills", "order": 60, "level": "everyday"},
)

#: Where a page from another package goes when it names no group, or names
#: the panel's own ``everyday`` group.
DEFAULT_GROUP = "more"

#: Paths a page may not take: the shell's own.
RESERVED = ("/api", "/static", "/pages", "/login", "/logout", "/healthz")
#: The pages that always ship with the panel and cannot be turned off.
CORE = frozenset({"dashboard", "settings", "plugins", "skills", "backup", "about", "panel"})
#: The panel's own distribution, to tell its pages from added ones.
OWN_DIST = "ovos-control-panel"

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
_PATH_RE = re.compile(r"^/[a-z0-9/_-]*$")
_KNOWN = {"api_version", "id", "path", "title", "heading", "group", "groups", "order",
          "needs", "icon", "html", "assets", "i18n", "routes", "uploads", "manual",
          "described", "answers"}
#: The largest upload a page may ask for, per request.
MAX_PAGE_UPLOAD = 64 * 1024 * 1024
_LANG_RE = re.compile(r"^[a-z]{2,3}(-[a-z0-9]{2,8})?$")
#: Limits on what a page brings, so one broken page cannot fill the memory.
MAX_HTML = 512 * 1024
MAX_STRINGS = 256 * 1024

#: The panel's own pages, in menu order. Used when the panel runs from a
#: source tree that was never installed, so its entry points are not known.
BUILTIN = (
    "dashboard", "setup", "tryit", "controls", "voice", "skills", "backup",
    "about", "voice_all", "skills_all", "plugins_all", "servers", "translate", "intents", "transformers", "personas",
    "plugins", "settings", "panel",
    "sound",
)


class PageError(ValueError):
    """A page description that cannot be used."""


@dataclass
class Page:
    """One loaded page."""

    id: str
    path: str
    key: str
    label: str
    group: str
    order: int
    needs: tuple[str, ...]
    html: str
    icon: str | None
    package: str
    version: str
    builtin: bool
    routes: Callable | None = None
    manual: str | None = None
    heading_key: str = ""
    heading: str = ""
    #: A whole document (the panel's pages that have not moved yet) is served
    #: as it is; anything else is the page's body, wrapped in the shell.
    fragment: bool = False
    #: The page's own strings, per language code.
    strings: dict[str, dict[str, str]] = field(default_factory=dict)
    #: The folder served under /pages/<id>/, if the page has one.
    assets: Any = None
    #: Routes of the page's own that take an upload: path -> largest body.
    uploads: dict[str, int] = field(default_factory=dict)
    #: The module the page was described in (ovos_skill_documents.panel).
    module: str = ""
    #: A page described in controlpanel.json: what the browser draws, and
    #: what the bus bridge may send for it (ref -> declaration).
    described: dict | None = None
    refs: dict = field(default_factory=dict)
    #: described by the panel, for a package that has no description of its own
    by_panel: bool = False

    def nav(self) -> dict[str, Any]:
        """What the browser's menu needs to know about the page."""
        icon = self.icon
        if not icon and not self.builtin and self.package:
            icon = menu_icon(self.package)
        out = {"id": self.id, "path": self.path, "key": self.key, "label": self.label,
               "group": self.group, "icon": icon}
        if not self.builtin and self.package:
            # so the Skills page can point to a skill's own page
            out["package"] = self.package
        if self.described is not None:
            # drawn from a controlpanel.json: a screen can draw it (/api/cp/<id>/page), not only the browser
            out["described"] = True
        return out

    def about(self) -> dict[str, Any]:
        """What the About page lists about the page."""
        return {"id": self.id, "path": self.path, "title": self.label, "group": self.group,
                "package": self.package, "version": self.version, "builtin": self.builtin,
                # drawn from a controlpanel.json: /api/cp/<id>/page has it
                "described": self.described is not None}


@dataclass
class Registry:
    """The pages that loaded, the groups, and what went wrong."""

    pages: list[Page] = field(default_factory=list)
    groups: list[dict[str, Any]] = field(default_factory=list)
    problems: list[dict[str, str]] = field(default_factory=list)

    def by_path(self) -> dict[str, Page]:
        return {p.path: p for p in self.pages}

    def by_id(self) -> dict[str, Page]:
        return {p.id: p for p in self.pages}

    def drop(self, page: Page, error: str) -> None:
        """Leave a page out after it loaded, with the reason."""
        self.pages = [p for p in self.pages if p is not page]
        self._strings_mark = None
        self.problems.append({"page": page.id, "package": page.package, "error": error})
        LOG.warning("page %s from %s left out: %s", page.id, page.package, error)

    def strings(self, lang: str, base: dict[str, str]) -> dict[str, str]:
        """The panel's strings for ``lang`` with every page's own merged in.

        The panel's own strings win: a page cannot change what another page,
        or the shell, says. A key two pages define differently keeps the first.
        """
        merged = dict(base)
        for page in self.pages:
            for key, value in (page.strings.get(lang) or {}).items():
                if key not in merged:
                    merged[key] = value
                elif merged[key] != value and key not in base:
                    LOG.info("page %s: key %s is already defined by another page", page.id, key)
        return merged

    def nav(self, prefs: Prefs | None = None) -> dict[str, Any]:
        """The menu, in order: groups that have pages, and the pages.

        ``prefs`` (from :func:`prefs`) turns pages off, moves them and orders
        and renames the groups, as ``webui.pages`` and ``webui.groups`` say.
        """
        prefs = prefs or Prefs()
        groups = {g["id"]: dict(g) for g in self.groups}
        for gid, change in prefs.rename.items():
            if gid in groups:
                groups[gid].update(change)
        rank = {g["id"]: i for i, g in enumerate(self.groups)}
        for i, gid in enumerate(prefs.group_order):
            if gid in rank and groups[gid]["level"] == "advanced":
                rank[gid] = -1000 + i
        seq = {p.id: i for i, p in enumerate(self.pages)}
        shown = []
        for page in self.pages:
            if page.id in prefs.disabled:
                continue
            item = page.nav()
            move = prefs.move.get(page.id) or {}
            if move.get("group") in groups:
                item["group"] = move["group"]
            order = move.get("order", page.order)
            shown.append((rank[item["group"]], order, seq[page.id], item))
        shown.sort(key=lambda x: x[:3])
        # Pages with the same title (two music services) say where they come from
        by_title: dict[str, list[dict[str, Any]]] = {}
        for x in shown:
            by_title.setdefault((x[3]["key"] or x[3]["label"]).lower(), []).append(x[3])
        pages = {p.id: p for p in self.pages}
        for same in by_title.values():
            if len(same) > 1:
                for item in same:
                    found = origin(pages[item["id"]])
                    if found:
                        item["from"] = found["name"] or found["package"]
        used = {x[3]["group"] for x in shown}
        ordered = sorted((g for g in groups.values() if g["id"] in used),
                         key=lambda g: (rank[g["id"]], g["id"]))
        shown_ids = {x[3]["id"] for x in shown}
        return {"groups": ordered, "pages": [x[3] for x in shown], "langs": self.langs(),
                "strings": self.strings_mark(),
                "pinned": [pid for pid in prefs.pinned if pid in shown_ids],
                "screen": {"frame_pages": prefs.frame_pages}}

    def strings_mark(self) -> str:
        """A short mark of the pages' strings: the browser keeps the strings
        it read until this changes (a page updated with new words)."""
        if getattr(self, "_strings_mark", None) is None:
            import hashlib
            text = json.dumps([[p.id, p.version, p.strings] for p in self.pages],
                              sort_keys=True, ensure_ascii=False, default=str)
            self._strings_mark = hashlib.sha1(text.encode()).hexdigest()[:10]
        return self._strings_mark

    def langs(self) -> list[str]:
        """Every language there are strings for: the panel's and the pages'."""
        found = {p.name[:-5] for p in resources.files("ovos_webui").joinpath("static", "i18n").iterdir()
                 if p.name.endswith(".json")}
        for page in self.pages:
            found.update(page.strings)
        return sorted(found - {"en"})

    def nav_json(self, prefs: Prefs | None = None) -> str:
        """The menu as JSON that is safe inside a ``<script>`` element."""
        return json.dumps(self.nav(prefs), ensure_ascii=False,
                          separators=(",", ":")).replace("</", "<\\/")

    # ── pages a package brings or takes away while the panel runs ───────────
    def uploads(self) -> dict[str, int]:
        """The upload routes the pages asked for, and how large each may be."""
        if getattr(self, "_uploads", None) is None:
            self._uploads = {path: size for page in self.pages for path, size in page.uploads.items()}
        return self._uploads

    def refresh_if_changed(self) -> bool:
        """Load the pages again when a package was installed or removed since
        they were read (:func:`installed_mark`); True when the menu changed.
        Cheap when nothing changed: a stat of each place packages are in."""
        mark = installed_mark()
        if getattr(self, "_installed", None) is None:
            self._installed = mark
            return False
        if mark == self._installed:
            return False
        self._installed = mark
        try:
            return self.refresh(load())
        except Exception as e:  # noqa: BLE001 - the pages already there keep working
            LOG.warning("could not read the pages again: %s", e)
            return False

    def refresh(self, new: Registry) -> bool:
        """Take the described pages (controlpanel.json) from ``new``: those of
        a package installed since come, those of one removed go. They all use
        the shared /api/cp/<id>/ routes, so nothing has to be mounted. A Python
        page brings routes of its own and needs the panel started again, so
        the Python pages stay as they are. True when the pages changed."""
        keep = [p for p in self.pages if p.described is None]
        taken_ids = {p.id for p in keep}
        taken_paths = {p.path for p in keep}
        fresh = [p for p in new.pages if p.described is not None
                 and p.id not in taken_ids and p.path not in taken_paths]
        before = sorted((p.id, p.package, p.version) for p in self.pages if p.described is not None)
        after = sorted((p.id, p.package, p.version) for p in fresh)
        if before == after:
            return False
        groups = {g["id"]: g for g in self.groups}
        for g in new.groups:
            groups.setdefault(g["id"], g)
        self.groups = sorted(groups.values(), key=lambda g: (g["order"], g["id"]))
        rank = {g["id"]: i for i, g in enumerate(self.groups)}
        pages = keep + [p for p in fresh if p.group in rank]
        pages.sort(key=lambda p: (rank.get(p.group, len(rank)), p.order, (p.label or p.id).casefold(), p.id))
        self.pages = pages
        own = {p.id for p in keep}
        self.problems = [x for x in self.problems if x.get("page") in own] + \
            [x for x in new.problems if x.get("page") not in own]
        self._strings_mark = None
        self._uploads = None
        gone = {x[0] for x in before} - {x[0] for x in after}
        came = {x[0] for x in after} - {x[0] for x in before}
        LOG.info("pages read again: new %s, gone %s", sorted(came) or "none", sorted(gone) or "none")
        return True


def installed_mark() -> tuple[tuple[str, int], ...]:
    """Where packages are installed (the folders on ``sys.path``) and when
    each last changed: pip adds or removes a ``*.dist-info`` folder in one of
    them for every install, upgrade and removal, which changes its time."""
    out = []
    for entry in sys.path:
        try:
            st = os.stat(entry or ".")
        except OSError:
            continue
        if stat.S_ISDIR(st.st_mode):
            out.append((entry, st.st_mtime_ns))
    return tuple(out)


# ── what the configuration says about the menu ───────────────────────────────
#: webui.screen.frame_pages
FRAME_PAGES = ("list", "one")


@dataclass
class Prefs:
    """``webui.pages`` and ``webui.groups``, checked."""

    disabled: frozenset = frozenset()
    move: dict[str, dict[str, Any]] = field(default_factory=dict)
    group_order: list[str] = field(default_factory=list)
    rename: dict[str, dict[str, str]] = field(default_factory=dict)
    #: the favourites, starred pages at the top of the menu (webui.pages.pinned)
    pinned: list[str] = field(default_factory=list)
    #: what a screen's menu does with a page it can't draw (webui.screen.frame_pages): "list" shows each one,
    #: "one" leaves them out and ends with one row for the whole panel
    frame_pages: str = "list"
    problems: list[str] = field(default_factory=list)


def prefs(webui: dict[str, Any] | None) -> Prefs:
    """Read ``webui.pages`` and ``webui.groups`` from the ``webui`` section.

    Anything malformed is skipped and named in ``problems``. The core pages
    cannot be turned off.
    """
    out = Prefs()
    webui = webui if isinstance(webui, dict) else {}
    pages_cfg = webui.get("pages") if isinstance(webui.get("pages"), dict) else {}
    groups_cfg = webui.get("groups") if isinstance(webui.get("groups"), dict) else {}
    disabled = set()
    for pid in pages_cfg.get("disabled") or ():
        if not isinstance(pid, str):
            out.problems.append(f"webui.pages.disabled: {pid!r} is not a page id")
        elif pid in CORE:
            out.problems.append(f"webui.pages.disabled: {pid} is a core page and stays on")
        else:
            disabled.add(pid)
    out.disabled = frozenset(disabled)
    for pid, change in (pages_cfg.get("move") or {}).items():
        if not isinstance(change, dict):
            out.problems.append(f"webui.pages.move.{pid}: not a mapping")
            continue
        move = {}
        if isinstance(change.get("group"), str):
            move["group"] = change["group"]
        if isinstance(change.get("order"), int) and not isinstance(change.get("order"), bool):
            move["order"] = change["order"]
        out.move[pid] = move
    pinned = pages_cfg.get("pinned") or []
    if isinstance(pinned, list):
        for pid in pinned:
            if isinstance(pid, str) and _ID_RE.match(pid):
                if pid not in out.pinned:
                    out.pinned.append(pid)
            else:
                out.problems.append(f"webui.pages.pinned: {pid!r} is not a page id")
    else:
        out.problems.append("webui.pages.pinned: not a list")
    screen_cfg = webui.get("screen") if isinstance(webui.get("screen"), dict) else {}
    frame = screen_cfg.get("frame_pages", "list")
    if frame in FRAME_PAGES:
        out.frame_pages = frame
    else:
        out.problems.append(f"webui.screen.frame_pages: {frame!r} is not one of {', '.join(FRAME_PAGES)}")
    order = groups_cfg.get("order") or []
    out.group_order = [g for g in order if isinstance(g, str)] if isinstance(order, list) else []
    for gid, change in (groups_cfg.get("rename") or {}).items():
        if isinstance(change, dict) and isinstance(change.get("label"), str) and change["label"].strip():
            # A renamed group shows the new label as written, in every language.
            out.rename[gid] = {"label": change["label"].strip()[:40],
                               "key": change["key"] if isinstance(change.get("key"), str) else ""}
        else:
            out.problems.append(f"webui.groups.rename.{gid}: needs a label")
    return out


# ── reading a description ────────────────────────────────────────────────────
def _resource(module: str, spec: Any):
    """A file given as a name next to the module, or as (package, name)."""
    if isinstance(spec, (tuple, list)) and len(spec) == 2:
        package, name = spec
    elif isinstance(spec, str):
        package, name = module, spec
    else:
        raise PageError(f"not a file: {spec!r}")
    if "/" in name or "\\" in name or name.startswith("."):
        raise PageError(f"not a plain file name: {name!r}")
    try:
        target = resources.files(package).joinpath(name)
    except (ModuleNotFoundError, TypeError) as e:
        raise PageError(f"cannot find {name!r} in {package}: {e}") from e
    if not target.is_file():
        raise PageError(f"{name!r} is missing from {package}")
    return target


def _folder(module: str, spec: Any):
    """A folder: a path next to the module, or (package, path). The path may
    have several parts ("gui/images"), none of them hidden or a parent."""
    if not spec:
        return None
    if isinstance(spec, (tuple, list)) and len(spec) == 2:
        module, spec = spec
    if not isinstance(spec, str) or "\\" in spec or spec.startswith("/") \
            or any(not part or part.startswith(".") for part in spec.split("/")):
        raise PageError(f"not a folder in the package: {spec!r}")
    try:
        target = resources.files(module).joinpath(*spec.split("/"))
    except (ModuleNotFoundError, TypeError) as e:
        raise PageError(f"cannot find {spec!r} in {module}: {e}") from e
    if not target.is_dir():
        raise PageError(f"the folder {spec!r} is missing from {module}")
    return target


def _strings(folder) -> dict[str, dict[str, str]]:
    """Read ``<lang>.json`` files: flat objects of text."""
    out: dict[str, dict[str, str]] = {}
    if folder is None:
        return out
    for item in folder.iterdir():
        name = item.name
        if not name.endswith(".json") or not item.is_file():
            continue
        code = name[:-5].lower().replace("_", "-")
        if not _LANG_RE.match(code):
            raise PageError(f"not a language file: {name}")
        # The browser asks for the language alone (da, not da-dk), so a
        # regional file counts for its language, unless that has a file too.
        lang = code.split("-")[0]
        if lang in out and code != lang:
            continue
        raw = item.read_bytes()
        if len(raw) > MAX_STRINGS:
            raise PageError(f"{name} is too large")
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise PageError(f"{name} is not JSON: {e}") from e
        if not isinstance(data, dict) or not all(
                isinstance(k, str) and isinstance(v, str) for k, v in data.items()):
            raise PageError(f"{name} must map keys to text")
        out[lang] = data
    return out


def _icon(module: str, spec: Any) -> str | None:
    if not spec:
        return None
    svg = _resource(module, spec).read_bytes()
    if b"<svg" not in svg[:512] or len(svg) > 16 * 1024:
        raise PageError("the icon is not a small SVG")
    return "data:image/svg+xml;base64," + base64.b64encode(svg).decode("ascii")


def _title(raw: Any) -> tuple[str, str]:
    if not isinstance(raw, dict) or not isinstance(raw.get("label"), str) or not raw["label"]:
        raise PageError("the title needs an English label")
    key = raw.get("key") or ""
    if not isinstance(key, str):
        raise PageError("the title key must be text")
    return key, raw["label"]


def parse(desc: Any, module: str, package: str, version: str, builtin: bool) -> tuple[Page, list]:
    """Check a page description and turn it into a :class:`Page`.

    Returns the page and the groups it defines. Raises :class:`PageError`.
    """
    if not isinstance(desc, dict):
        raise PageError("the description is not a dict")
    version_wanted = desc.get("api_version")
    if version_wanted not in API_VERSIONS:
        raise PageError(f"written for page contract version {version_wanted!r}; "
                        f"this panel supports {sorted(API_VERSIONS)}")
    unknown = set(desc) - _KNOWN
    if unknown:
        LOG.info("page %s: ignoring fields this panel does not know: %s",
                 desc.get("id"), ", ".join(sorted(unknown)))
    if builtin and desc.get("described"):
        return _parse_own_described(desc, module, version)
    pid = desc.get("id")
    if not isinstance(pid, str) or not _ID_RE.match(pid):
        raise PageError(f"not a page id: {pid!r}")
    path = desc.get("path")
    if not isinstance(path, str) or not _PATH_RE.match(path) or "//" in path \
            or (len(path) > 1 and path.endswith("/")):
        raise PageError(f"not a page path: {path!r}")
    if any(path == r or path.startswith(r + "/") for r in RESERVED):
        raise PageError(f"{path} belongs to the panel itself")
    key, label = _title(desc.get("title"))
    group = desc.get("group")
    if not isinstance(group, str) or not _ID_RE.match(group):
        raise PageError(f"not a group: {group!r}")
    order = desc.get("order", 100)
    if not isinstance(order, int) or isinstance(order, bool):
        raise PageError("the order must be a whole number")
    needs = desc.get("needs") or ()
    if isinstance(needs, str) or not all(isinstance(n, str) and n for n in needs):
        raise PageError("needs must be a list of package names")
    routes = desc.get("routes")
    if routes is not None and not callable(routes):
        raise PageError("routes must be a function")
    uploads = {}
    for upath, size in (desc.get("uploads") or {}).items():
        if not isinstance(upath, str) or not upath.startswith("/api/") or "{" in upath \
                or not isinstance(size, int) or isinstance(size, bool) or size <= 0:
            raise PageError(f"uploads: {upath!r} must be one of the page's /api/ routes, with a size in bytes")
        uploads[upath] = min(size, MAX_PAGE_UPLOAD)
    if uploads and routes is None:
        raise PageError("uploads are for routes the page adds, and it adds none")
    groups = []
    for raw in desc.get("groups") or ():
        if not isinstance(raw, dict) or not _ID_RE.match(str(raw.get("id", ""))):
            raise PageError(f"not a group definition: {raw!r}")
        gkey, glabel = _title(raw.get("title"))
        level = raw.get("level", "advanced")
        if level not in ("everyday", "advanced"):
            raise PageError(f"a group level is everyday or advanced, not {level!r}")
        groups.append({"id": raw["id"], "key": gkey, "label": glabel,
                       "order": int(raw.get("order", 100)), "level": level})
    heading_key, heading = (key, label) if desc.get("heading") is None else _title(desc["heading"])
    raw_html = _resource(module, desc.get("html")).read_bytes()
    if len(raw_html) > MAX_HTML:
        raise PageError("the page's HTML is too large")
    html = raw_html.decode("utf-8")
    page = Page(id=pid, path=path, key=key, label=label, group=group, order=order,
                needs=tuple(needs), html=html, icon=_icon(module, desc.get("icon")),
                package=package, version=version, builtin=builtin, routes=routes,
                manual=desc.get("manual"), heading_key=heading_key, heading=heading,
                fragment=not html.lstrip()[:15].lower().startswith("<!doctype"),
                strings=_strings(_folder(module, desc.get("i18n"))),
                assets=_folder(module, desc.get("assets")), uploads=uploads, module=module)
    return page, groups


# ── finding the pages ────────────────────────────────────────────────────────
class _Own:
    """One of the panel's own pages, as a source to load."""

    def __init__(self, name: str):
        self.name = name.replace("_", "-")
        self.value = f"{__name__}.{name}:PAGE"
        self.dist = None

    def load(self):
        return importlib.import_module(self.value.split(":", 1)[0]).PAGE


def _own_pages() -> list:
    return [_Own(name) for name in BUILTIN]


def _extensions() -> list:
    """The pages panel extensions register (never the panel's own: those
    are read from BUILTIN, whatever an old install's metadata says)."""
    try:
        eps = list(metadata.entry_points(group=ENTRY_POINT))
    except Exception as e:  # noqa: BLE001 - broken metadata must not stop the panel
        LOG.warning("could not read the %s entry points: %s", ENTRY_POINT, e)
        return []
    return [ep for ep in eps
            if (getattr(getattr(ep, "dist", None), "name", "") or "").lower() != OWN_DIST]


def _own_version() -> str:
    from ovos_webui.version import __version__
    return __version__


@functools.lru_cache(maxsize=1)
def _asset_version() -> str:
    """The version in the asset links: the panel's version and a short mark
    of its static files, so a change to them is fetched even when the
    version number stays the same (a checkout, a test build)."""
    import hashlib
    static = Path(__file__).resolve().parent.parent / "static"
    h = hashlib.sha1()
    for f in sorted(static.rglob("*")):
        if f.is_file():
            st = f.stat()
            h.update(f"{f.relative_to(static)}:{st.st_size}:{int(st.st_mtime)}".encode())
    return f"{_own_version()}.{h.hexdigest()[:8]}"


def _sources(eps: list | None) -> list[tuple[str, Callable[[], Any], str, str, str]]:
    """(name, loader, module, package, version) for every Python page: the
    panel's own and the extensions', or ``eps`` (tests)."""
    eps = _own_pages() + _extensions() if eps is None else eps
    found = []
    for ep in eps:
        dist = getattr(ep, "dist", None)
        package = getattr(dist, "name", None) or OWN_DIST
        version = getattr(dist, "version", None) or _own_version()
        module = ep.value.split(":", 1)[0].strip()
        found.append((ep.name, ep.load, module, package, version))
    return found


def _replaces(new: Page, old: Page) -> bool:
    """A package that has both kinds of page keeps the described one."""
    return new.package == old.package and new.described is not None and old.described is None


def _takes_over(new: Page, old: Page) -> bool:
    """Whether ``new`` replaces ``old``, a page with the same id:

    - a page from another package replaces one of the panel's own that is not
      core (the plugin that does the work brings it);
    - any package's own page replaces one the panel describes for a plugin
      (the Mark-1 extension's editors over the panel's plain Mark-1 page).
    """
    if old.builtin and not new.builtin and old.id not in CORE:
        return True
    return old.by_panel and not new.by_panel and not new.builtin


def _described_sources(found: list) -> list:
    """The pages described in controlpanel.json files, as sources."""
    out = []
    for f in found:
        out.append((f"{f.package} ({getattr(f, 'file', described.FILE)})", (lambda f=f: f),
                    f.module, f.package, f.version))
    return out


def _own_skill_id(package: str) -> str | None:
    """The skill a package registers, if it registers exactly one: the name
    of its opm.skill entry point, which is the skill's id."""
    from importlib import metadata

    from ovos_webui import skillinfo
    try:
        names = {ep.name for ep in metadata.distribution(package).entry_points
                 if ep.group in skillinfo.SKILL_GROUPS}
    except (metadata.PackageNotFoundError, Exception):  # noqa: BLE001 - no skill then
        return None
    return names.pop() if len(names) == 1 else None


def parse_described(found: Any, package: str, version: str, own: bool = False,
                    strings: dict[str, dict[str, str]] | None = None) -> tuple[Page, list]:
    """Check a controlpanel.json and turn it into a :class:`Page`."""
    data = found.data
    try:
        page_data, refs = described.check(data, package, skill_id=_own_skill_id(package),
                                          config_roots=described.config_roots(package),
                                          modules=described.plugin_modules(package),
                                          by_panel=bool(getattr(found, "by_panel", False)), own=own)
    except described.DescribedError as e:
        raise PageError(str(e)) from e
    pid = data.get("id")
    if not isinstance(pid, str) or not _ID_RE.match(pid):
        raise PageError(f"not a page id: {pid!r}")
    path = data.get("path") or "/" + pid
    if not isinstance(path, str) or not _PATH_RE.match(path) or "//" in path \
            or (len(path) > 1 and path.endswith("/")):
        raise PageError(f"not a page path: {path!r}")
    if any(path == r or path.startswith(r + "/") for r in RESERVED):
        raise PageError(f"{path} belongs to the panel itself")
    try:
        title = described._label(data.get("title"), "title")  # noqa: SLF001
        heading = described._label(data["heading"], "heading") if data.get("heading") else title  # noqa: SLF001
        pictures = described.pictures(found.root, data.get("pictures"))
    except described.DescribedError as e:
        raise PageError(str(e)) from e
    try:
        icon = described.icon(found.root, data.get("icon"))
    except described.DescribedError as e:
        # a broken icon costs the page its icon, not its place in the menu
        LOG.warning("page %s from %s: %s; the panel's own icon stands in", pid, package, e)
        icon = None
    group = data.get("group", DEFAULT_GROUP)
    if not isinstance(group, str) or not _ID_RE.match(group):
        raise PageError(f"not a group: {group!r}")
    order = data.get("order", 100)
    if not isinstance(order, int) or isinstance(order, bool):
        raise PageError("the order must be a whole number")
    needs = data.get("needs") or [package]
    if isinstance(needs, str) or not all(isinstance(n, str) and n for n in needs):
        raise PageError("needs must be a list of package names")
    if strings is None:
        strings = getattr(found, "strings", None) or described.strings(found.root)
    english = described.english(page_data, strings)
    groups = []
    for raw in data.get("groups") or ():
        if not isinstance(raw, dict) or not _ID_RE.match(str(raw.get("id", ""))):
            raise PageError(f"not a group definition: {raw!r}")
        gtitle = raw.get("title")
        if isinstance(gtitle, str) and described.is_key(gtitle):
            # a label, in English from the package's strings
            gkey, glabel = gtitle, english.get(gtitle) or (strings.get("en") or {}).get(gtitle) or raw["id"]
        else:
            gkey, glabel = _title(gtitle)
        level = raw.get("level", "advanced")
        if level not in ("everyday", "advanced"):
            raise PageError(f"a group level is everyday or advanced, not {level!r}")
        groups.append({"id": raw["id"], "key": gkey, "label": glabel,
                       "order": int(raw.get("order", 100)), "level": level})
    label = english.get(title["key"]) or title.get("en") or pid
    page_data["en"] = english
    body = json.dumps(page_data, ensure_ascii=False).replace("</", "<\\/")
    html = (f'<div id="cp-page" data-page="{pid}"></div>\n'
            f'<script type="application/json" id="cp-desc">{body}</script>\n'
            '<script src="/static/described.js"></script>\n')
    page = Page(id=pid, path=path, key=title["key"], label=label, group=group, order=order,
                needs=tuple(needs), html=html, icon=icon, package=package, version=version,
                builtin=False, heading_key=heading["key"],
                heading=english.get(heading["key"]) or heading.get("en") or label,
                fragment=True, strings=strings, module=found.module, assets=pictures,
                described=page_data, refs=refs, by_panel=bool(getattr(found, "by_panel", False)),
                # its routes are the ones every described page shares
                # (described.mount_shared), under /api/cp/<id>/
                # an upload's body may be as large as its block says
                uploads={f"/api/cp/{pid}/upload": max(b["max_mb"] for b in page_data["blocks"]
                                                      if b["type"] == "upload") * 1024 * 1024 + 64 * 1024}
                if any(b["type"] == "upload" for b in page_data["blocks"]) else {})
    return page, groups


def _parse_own_described(desc: dict, module: str, version: str) -> tuple[Page, list]:
    """One of the panel's own pages described in a controlpanel.json, as a
    skill's page is – so any screen that draws those (ovos-gui-web on a
    device) draws it too. Its messages (``ovos.webui.<page>.…``) are answered
    in the panel itself (``answers``), never over the bus."""
    try:
        data = json.loads(_resource(module, desc["described"]).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise PageError(f"{desc['described']} is not JSON: {e}") from e
    if not isinstance(data, dict):
        raise PageError(f"{desc['described']} is not a page")
    data = {**data, "id": desc["id"], "path": desc.get("path") or "/" + desc["id"]}
    data.pop("icon", None)
    found = described.Found(package=OWN_DIST, version=version, module=module,
                            root=Path(str(resources.files(module))), data=data)
    answers = desc.get("answers") or {}
    if not isinstance(answers, dict) or not all(callable(f) for f in answers.values()):
        raise PageError("answers map the page's messages to functions")
    page, groups = parse_described(found, OWN_DIST, version, own=True,
                                   strings=_strings(_folder(module, desc.get("i18n"))))
    for msg in answers:
        if not msg.startswith(page.described["bus"] or "-"):
            raise PageError(f"{msg} is not one of the page's messages")
    described.answer_here(answers)
    page.builtin = True
    page.needs = tuple(desc.get("needs") or ())
    # the page's own API stays as it was (scripts, older screens): /api/backup, /api/restore …
    page.routes = desc.get("routes")
    if desc.get("html"):
        # a page the browser shows as it always has (the Setup guide, which puts its own
        # steps and a distribution's together), while a device's screen draws the description
        raw_html = _resource(module, desc["html"]).read_bytes()
        if len(raw_html) > MAX_HTML:
            raise PageError("the page's HTML is too large")
        page.html = raw_html.decode("utf-8")
        page.fragment = not page.html.lstrip()[:15].lower().startswith("<!doctype")
    page.group = desc.get("group", page.group)
    page.order = desc.get("order", page.order)
    page.icon = _icon(module, desc.get("icon"))
    page.module = module
    if desc.get("title"):
        page.key, page.label = _title(desc["title"])
    if desc.get("heading"):
        page.heading_key, page.heading = _title(desc["heading"])
    return page, groups


def load(eps: list | None = None, files: list | None = None) -> Registry:
    """Load every page. ``eps`` replaces the panel's own Python pages and
    ``files`` the controlpanel.json files found (tests); with ``eps`` given
    and no ``files``, none are looked for."""
    reg = Registry(groups=[dict(g) for g in GROUPS])
    known_groups = {g["id"] for g in reg.groups}
    paths: dict[str, str] = {}
    ids: set[str] = set()
    loaded: list[tuple[Page, list]] = []
    if files is None:
        files = [] if eps is not None else described.discover()
    for name, loader, module, package, version in _sources(eps) + _described_sources(files):
        builtin = package.lower() == OWN_DIST
        try:
            desc = loader()
            if isinstance(desc, described.Found):
                page, groups = parse_described(desc, package, version)
            else:
                page, groups = parse(desc, module, package, version, builtin)
            if not builtin and page.group == "everyday":
                # the everyday pages are the panel's own: another package's
                # page goes with the rest, unless the configuration moves it
                page.group = DEFAULT_GROUP
            other = next((p for p, _ in loaded if p.id == page.id), None)
            if other is not None and _replaces(page, other):
                loaded = [(p, g) for p, g in loaded if p is not other]
                ids.discard(other.id)
                paths.pop(other.path, None)
            elif other is not None and _replaces(other, page):
                continue
            elif other is not None and _takes_over(page, other):
                # the plugin that owns the hardware brings its own page:
                # the panel's built-in one steps aside
                LOG.info("page %s from %s takes the place of the panel's own", page.id, package)
                loaded = [(p, g) for p, g in loaded if p is not other]
                ids.discard(other.id)
                paths.pop(other.path, None)
            elif other is not None and _takes_over(other, page):
                LOG.info("page %s: %s brings its own, so the panel's is left out",
                         page.id, other.package)
                continue
            if page.id in ids:
                raise PageError(f"another page already has the id {page.id}")
            if page.path in paths:
                raise PageError(f"{page.path} is already the {paths[page.path]} page")
        except Exception as e:  # noqa: BLE001 - a broken page is left out, not fatal
            reg.problems.append({"page": name, "package": package, "error": str(e)})
            LOG.warning("page %s from %s left out: %s", name, package, e)
            continue
        ids.add(page.id)
        paths[page.path] = page.id
        loaded.append((page, groups))
    for page, groups in loaded:
        for g in groups:
            if g["id"] in known_groups:
                continue
            known_groups.add(g["id"])
            reg.groups.append(g)
    for page, _ in loaded:
        if page.group not in known_groups:
            reg.problems.append({"page": page.id, "package": page.package,
                                 "error": f"no group called {page.group}"})
            continue
        reg.pages.append(page)
    reg.groups.sort(key=lambda g: (g["order"], g["id"]))
    rank = {g["id"]: i for i, g in enumerate(reg.groups)}
    # the same place in a group: by title, so a group of many skills reads A to Z
    reg.pages.sort(key=lambda p: (rank[p.group], p.order, (p.label or p.id).casefold(), p.id))
    reg._installed = installed_mark()
    return reg


# ── what a page needs ────────────────────────────────────────────────────────
#: Packages that only exist where the assistant itself runs. Without any of
#: them the panel runs apart from the device (in its own container, say), its
#: packages say nothing about the device's, and no page is hidden.
ASSISTANT_PACKAGES = ("ovos-core", "ovos-audio", "ovos-dinkum-listener", "ovos-phal")


def colocated(have: dict[str, str] | None = None) -> bool:
    """Whether the panel shares its environment with the assistant."""
    from ovos_webui.pypi import installed_versions

    have = installed_versions() if have is None else have
    return any(p in have for p in ASSISTANT_PACKAGES)


def needs(reg: Registry, have: dict[str, str] | None = None) -> dict[str, Any]:
    """Per page with needs: is one of the packages it names installed here?"""
    from ovos_webui.pypi import installed_versions

    have = installed_versions() if have is None else have
    out = {}
    for page in reg.pages:
        if page.needs:
            out[page.id] = {"met": any(p.lower() in have for p in page.needs),
                            "suggest": page.needs[0]}
    return {"colocated": colocated(have), "needs": out}


_NAV_SLOT = re.compile(r"</head>", re.I)


def _shell() -> str:
    return resources.files("ovos_webui").joinpath("static", "shell.html").read_text(encoding="utf-8")


def _esc(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


# ── where an added page comes from ───────────────────────────────────────────
#: (package, version, language) -> what origin() found; a package's files do
#: not change while its version stays the same
_ORIGINS: dict[tuple[str, str, str], dict[str, Any]] = {}


def origin(page: Page, lang: str | None = None) -> dict[str, Any] | None:
    """Where a page that is not the panel's own comes from: its package and
    version, and for a skill its name in the device's language and its icon,
    from its skill.json. Two pages can then be told apart (two music services
    with near the same page), and a page cannot pass for the panel's own.
    None for the panel's own pages."""
    if page.builtin or not page.package:
        return None
    from ovos_webui import skillinfo
    lang = lang or skillinfo._device_lang()  # noqa: SLF001 - one reading of the language
    key = (page.package, page.version or "", lang)
    if key not in _ORIGINS:
        found: dict[str, Any] = {"package": page.package, "version": page.version or "",
                                 "name": None, "icon": None}
        try:
            info = skillinfo._local_info(metadata.distribution(page.package), lang)  # noqa: SLF001
            found["name"] = info.get("title")
            if info.get("is_ovos_skill") and skillinfo._icon_allowed(info.get("icon_url")):  # noqa: SLF001
                found["icon"] = f"/api/skillinfo/{page.package}/icon"
        except Exception as err:  # noqa: BLE001 - the package and version are enough
            LOG.debug("page %s: no skill.json read from %s: %s", page.id, page.package, err)
        if not found["name"]:
            found["name"] = _skill_json_name(page, lang)
        if not found["icon"]:
            found["icon"] = generic_icon(page.package)
        _ORIGINS[key] = found
    return _ORIGINS[key]


#: The panel's own icon for each kind of package; any other kind of plugin
#: gets the puzzle piece.
KIND_ICONS = {"skill": "skill", "phal": "phal", "tts": "tts", "stt": "stt",
              "wake_word": "wake_word", "vad": "wake_word", "gui": "gui",
              "media": "media", "media_provider": "media", "translate": "language",
              "lang_detect": "language", "persona": "persona", "home": "home",
              "calendar": "calendar", "microphone": "stt", "panel_page": "panel_page",
              "adventure": "skill", "tv_provider": "skill",
              "radio_provider": "media"}


def menu_icon(package: str) -> str:
    """The menu's stand-in for a page whose package brings no icon (or one
    the menu cannot use): an outline, as the menu draws icons as masks."""
    from ovos_webui.pypi import classify
    return "/static/nav/page-skill.svg" if classify(package) == "skill" else "/static/nav/page-plugin.svg"


def generic_icon(package: str) -> str:
    """The panel's own icon for a package that brings none, by its kind."""
    from ovos_webui.pypi import classify
    return "/static/icons/" + KIND_ICONS.get(classify(package) or "", "plugin") + ".svg"


def _skill_json_name(page: Page, lang: str) -> str | None:
    """A skill's name from the skill.json next to its code, for an install
    whose file list does not name it (an editable install)."""
    from ovos_webui import skillinfo
    top = (page.module or "").split(".")[0]
    if not top:
        return None
    try:
        locale = resources.files(top).joinpath("locale")
        # named as pick_skill_json knows them: locale/<lang>/skill.json
        paths = [f"locale/{d.name}/skill.json" for d in locale.iterdir()
                 if d.joinpath("skill.json").is_file()]
        chosen = skillinfo.pick_skill_json(paths, lang)
        if chosen:
            folder = chosen.split("/")[1]
            raw = locale.joinpath(folder).joinpath("skill.json").read_bytes()
            return skillinfo._from_skill_json(raw).get("title")  # noqa: SLF001
    except Exception:  # noqa: BLE001 - no name, then
        return None
    return None


def _origin_html(page: Page) -> str:
    """The line at the foot of an added page that says where it comes from:
    the skill's own name, its package and version."""
    found = origin(page)
    if not found:
        return ""
    name = f'<span class="page-origin-name">{_esc(found["name"])}</span> · ' if found["name"] else ""
    pkg = _esc(found["package"] + (" " + found["version"] if found["version"] else ""))
    by = (' · <span class="page-origin-by" data-i18n="page.byPanel">described by the control panel</span>'
          if page.by_panel else "")
    return (f'\n<p class="page-origin" data-package="{_esc(found["package"])}">'
            f'<span data-i18n="page.from">From</span> {name}<span class="page-origin-pkg">{pkg}</span>{by}</p>')


def render(page: Page, nav_json: str, brand: dict[str, Any] | None = None) -> str:
    """The page as served: with the menu data in its head, and a page body
    wrapped in the shell's header, menu and main, in the distribution's name.

    A heading with no key that is just the default name (the Dashboard's)
    shows the distribution's name instead.
    """
    from ovos_webui import branding

    brand = brand or branding.read({})
    tag = f'<script type="application/json" id="ovos-nav">{nav_json}</script>\n'
    if page.fragment:
        heading = page.heading
        if not page.heading_key and heading == branding.DEFAULT_NAME:
            heading = brand["name"]
        mark = ('<img class="brand-logo" src="/static/branding/logo" alt="">'
                if branding.logo_file(brand) else
                '<div class="wave" id="wave" aria-hidden="true">' + "<i></i>" * 28 + "</div>")
        parts = {"title": _esc(page.label), "heading": _esc(heading),
                 "heading_key": f' data-i18n="{_esc(page.heading_key)}"' if page.heading_key else "",
                 "id": _esc(page.id), "nav": tag, "brand": _esc(brand["name"]), "mark": mark,
                 "origin": _origin_html(page),
                 # the version in the asset links, so a browser fetches the
                 # new stylesheet and script after an update instead of
                 # running an old script against new pages
                 "v": _esc(_asset_version()),
                 "html_attrs": branding.html_attrs(branding.appearance())}
        out = _shell()
        for name, value in parts.items():
            out = out.replace("{{" + name + "}}", value)
        out = branding.with_icon(out, brand)
        # The body goes in last, so text in it that looks like a slot stays text.
        return out.replace("{{body}}", page.html)
    html, n = _NAV_SLOT.subn(tag + "</head>", page.html, count=1)
    return html if n else tag + page.html


# ── a page's own routes ──────────────────────────────────────────────────────
@dataclass
class Routes:
    """What a page's ``routes`` function is given.

    ``api`` and ``privileged`` are routers under ``/api`` with the panel's sign
    in and cross-site checks already on them; ``privileged`` also always needs
    the token. ``need_bus()`` returns the message bus, or answers 503 when it
    is not reachable; ``bus()`` returns it or ``None``, for a change that
    should tell the device if it can. ``config`` is the panel's configuration
    module.
    """

    api: Any
    privileged: Any
    need_bus: Callable[[], Any]
    config: Any
    bus: Callable[[], Any] = lambda: None


_PARAM_RE = re.compile(r"\{[^}]*\}")


@functools.lru_cache(maxsize=4096)
def _matcher(path: str):
    """A regex for a route path: each {param} matches one path segment."""
    parts = _PARAM_RE.split(path)
    return re.compile("^" + "[^/]+".join(re.escape(p) for p in parts) + "$")


@functools.lru_cache(maxsize=4096)
def _sample(path: str) -> str:
    """A concrete path a route template answers, with every {param} filled in."""
    return _PARAM_RE.sub("x", path)


def _clashes(mine: set[tuple[str, str]], others: set[tuple[str, str]], both_ways: bool) -> set[tuple[str, str]]:
    """The routes in ``mine`` that one in ``others`` would answer (and, with
    ``both_ways``, that would answer one of ``others``). Only routes with the
    same method can clash, so ``others`` is looked at per method."""
    by_method: dict[str, list[str]] = {}
    for method, path in others:
        by_method.setdefault(method, []).append(path)
    out = set()
    for method, path in mine:
        for other in by_method.get(method, ()):
            if _matcher(path).match(_sample(other)) or (both_ways and _matcher(other).match(_sample(path))):
                out.add((method, path))
                break
    return out


def mount_routes(reg: Registry, make: Callable[[Page], Routes], taken: set[tuple[str, str]],
                 include: Callable[[Routes], None]) -> None:
    """Let each page with ``routes`` add its API routes.

    Pages' routes are matched before the shell's, so a page must not take an
    address the shell answers, not even through a ``{param}``; and a page must
    not add a route an earlier page would answer first. A page that does, or
    whose function fails, is left out entirely: its HTML would not work
    without its routes.
    """
    shell = set(taken)
    earlier: set[tuple[str, str]] = set()
    for page in list(reg.pages):
        if page.routes is None:
            continue
        r = make(page)
        try:
            page.routes(r)
        except Exception as e:  # noqa: BLE001 - a broken page is left out, not fatal
            reg.drop(page, f"its routes failed: {e}")
            continue
        mine = set()
        for router in (r.api, r.privileged):
            for route in router.routes:
                for method in getattr(route, "methods", None) or ():
                    mine.add((method, route.path))
        # a described page's upload is the shared routes' (/api/cp/<id>/upload), not its own
        undeclared = sorted(p for p in page.uploads
                            if not any(path == p for _, path in mine) and not p.startswith("/api/cp/"))
        if undeclared:
            reg.drop(page, "uploads names routes it does not add: " + ", ".join(undeclared))
            continue
        clash = sorted(_clashes(mine, shell, False) | _clashes(mine, earlier, True))
        if clash:
            reg.drop(page, "it adds routes that already exist: "
                     + ", ".join(f"{m} {p}" for m, p in clash))
            continue
        earlier |= mine
        include(r)
