"""Pages described in a file: ``controlpanel.json``.

A skill or plugin can describe its page as data instead of bringing HTML and
Python (see ``docs/pages.md``, "Pages described in a file"). The panel finds
the file next to the package's ``skill.json`` without importing the package,
checks it, and draws it in the browser (``static/described.js``). The page
talks to its skill only through the bus messages the file declares, and only
with the data the file says (:func:`message_for`).

Nothing here imports or runs code from the package.
"""
from __future__ import annotations

import base64
import importlib.util
import json
import logging
import re
import threading
import time
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

FILE = "controlpanel.json"
#: The versions of the format this panel draws.
VERSIONS = frozenset({1})
MAX_FILE = 256 * 1024
#: A package's other pages, named in its controlpanel.json's "pages": files
#: beside it, as controlpanel-guardian.json, at most this many
MORE_PAGES = 20
_MORE_RE = re.compile(r"^controlpanel-[a-z0-9][a-z0-9-]{0,62}\.json$")
MAX_STRINGS = 256 * 1024
MAX_ICON = 16 * 1024
#: The blocks this panel draws. A block of another type is drawn as "this
#: needs a newer control panel", and the rest of the page still works.
BLOCKS = frozenset({"text", "status", "list", "actions", "form", "choice", "upload", "module", "provider", "qr", "job", "packages"})
FIELD_TYPES = frozenset({"text", "password", "url", "number", "slider", "checkbox", "select", "lines", "time"})
_URL_RE = re.compile(r"^https?://[^\s/]+\S*$")
#: a time of day for a "time" field, 24-hour: 00:00 to 23:59
_TIME_RE = re.compile(r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
#: A page's messages start with its own prefix, never with one of these.
RESERVED_BUS = ("mycroft.", "ovos.skills.", "ovos.skill.", "ovos.common_play.", "ovos.phal.",
                "ovos.PHAL.", "ovos.intent", "ovos.utterance", "ovos.webui.", "system.",
                "recognizer_loop:", "speak", "intent.", "skill.", "gui.", "enclosure.",
                "opm.", "ovos.persona", "ovos.pipeline", "ovos.language", "ovos.session")
_BUS_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*(\.[a-z0-9_-]+)*\.$")
_MSG_RE = re.compile(r"^[a-z0-9][a-z0-9_.:-]{0,127}$")
_PACKAGE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,98}[A-Za-z0-9]$")
_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
_FIELD_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,63}$")
_TYPED_RE = re.compile(r"^[A-Z0-9]{2,20}$")
#: a field in an answer, maybe nested: "ports.outputs"
_PATH_RE = re.compile(r"^[a-z_][a-z0-9_]{0,63}(\.[a-z_][a-z0-9_]{0,63}){0,3}$")
MAX_DATA = 4096
#: An upload goes to the skill over the bus in parts of this size, so no
#: message is larger than the bus takes; a file is at most MAX_UPLOAD_MB.
UPLOAD_PART = 512 * 1024
#: the most messages a page the panel brings may name
MAX_MESSAGES = 30
#: what a listening list keeps: rows, and the size of a message
MAX_HEARD_ROWS = 200
MAX_HEARD = 8 * 1024
MAX_UPLOAD_MB = 64
_EXT_RE = re.compile(r"^\.[a-z0-9]{1,10}$")
_LANG_DIR = re.compile(r"^[a-zA-Z]{2,3}([-_][a-zA-Z0-9]{2,8})?$")
_CONFIG_RE = re.compile(r"^[A-Za-z0-9_-]+(\.[A-Za-z0-9_.-]+)*$")
#: What a download may be.
DOWNLOAD_TYPES = frozenset({"audio/midi", "audio/mpeg", "audio/ogg", "audio/wav", "audio/flac",
                            "application/pdf", "text/plain", "application/json", "image/png",
                            "image/jpeg", "image/webp", "application/epub+zip", "text/csv",
                            "application/gzip"})
#: What a locked file is called: name.ovosbackup, as the backup page always named it (#209).
LOCKED_ENDING = ".ovosbackup"
#: A download may be locked with a passphrase in the browser before it is saved.
LOCKS = ("optional", "required")
#: The prefix of the panel's own described pages, answered in the panel itself (answer_here).
OWN_BUS = "ovos.webui."
#: Message type -> the panel's own answer, for its own described pages: no bus, no skill.
ANSWERED_HERE: dict[str, Any] = {}


def answer_here(handlers: dict[str, Any]) -> None:
    """The panel answers these messages of its own pages itself (``ovos.webui.…``):
    each a function of the message's data returning the answer's data. One that
    raises ValueError or LookupError is answered as an error."""
    for msg, fn in handlers.items():
        if not msg.startswith(OWN_BUS):
            raise ValueError(f"only the panel's own messages are answered here, not {msg}")
        ANSWERED_HERE[msg] = fn
#: What a page with a ``packages`` block shows of the panel's installer
JOB_QUERY = OWN_BUS + "plugins.job"
#: how many packages a block may offer
MAX_PACKAGES = 40
#: An action whose message says one of these asks before it runs.
DESTRUCTIVE = ("delete", "remove", "forget", "reset", "wipe", "erase")
MAX_VALUE = 2000


class DescribedError(ValueError):
    """The file does not follow the format."""


@dataclass
class Found:
    """A ``controlpanel.json`` in an installed package."""

    package: str
    version: str
    module: str
    root: Path
    data: dict
    #: described by the panel, for a package that has no description of its own
    by_panel: bool = False
    #: the page's strings, when the panel made them (a skill's settings page);
    #: otherwise they are read from ``root/locale``
    strings: dict | None = None
    #: the file it was read from: controlpanel.json, or one of the package's
    #: other pages (more_pages)
    file: str = FILE


# ── finding the files ────────────────────────────────────────────────────────
def _listed_files(dist: metadata.Distribution) -> list[str]:
    """The files a distribution says it installed, from its RECORD (or an
    egg's SOURCES.txt), read as text. ``dist.files`` would look up every one
    of them on the disk first, tens of thousands for a device's packages and
    slow on a slow disk; only the names are needed here."""
    for name in ("RECORD", "SOURCES.txt"):
        try:
            text = dist.read_text(name)
        except Exception:  # noqa: BLE001
            text = None
        if text:
            return [line.split(",", 1)[0].strip().strip('"') for line in text.splitlines() if line.strip()]
    return []


def _tops(dist: metadata.Distribution) -> list[str]:
    """The top-level packages a distribution installs, without importing them."""
    tops: list[str] = []
    try:
        text = dist.read_text("top_level.txt") or ""
        tops += [t.strip() for t in text.splitlines() if t.strip()]
    except Exception:  # noqa: BLE001
        pass
    try:
        for ep in dist.entry_points:
            if ep.group.startswith(("opm.", "neon.", "mycroft.", "ovos.")):
                tops.append(ep.value.split(":", 1)[0].split(".", 1)[0].strip())
    except Exception:  # noqa: BLE001
        pass
    for f in _listed_files(dist):
        parts = f.split("/")
        if len(parts) == 2 and parts[1] == FILE:
            tops.append(parts[0])
    seen, out = set(), []
    for t in tops:
        if t and t.isidentifier() and t not in seen:
            seen.add(t)
            out.append(t)
    return out


def _package_dir(top: str) -> Path | None:
    """Where a top-level package lives. find_spec of a top-level name finds
    it without running it."""
    try:
        spec = importlib.util.find_spec(top)
    except (ImportError, ValueError):
        return None
    if spec is None:
        return None
    for location in spec.submodule_search_locations or ():
        return Path(location)
    return None


#: entry point groups that make a package an OVOS plugin whatever its name
PLUGIN_GROUPS = ("opm.pipeline",)


def _plugs_into_ovos(dist: metadata.Distribution) -> bool:
    """Whether a package brings an OVOS plugin by an entry point in
    :data:`PLUGIN_GROUPS`, though its name says nothing of it."""
    try:
        return any(ep.group in PLUGIN_GROUPS for ep in dist.entry_points)
    except Exception:  # noqa: BLE001 - broken metadata: not one
        return False


def own_packages() -> set[str]:
    """A distribution's own packages that bring pages, though not named like
    an OVOS skill or plugin (``webui.pages.packages``: ``["mydistro-house"]``)."""
    from packaging.utils import canonicalize_name
    try:
        from ovos_webui import configio
        raw = (configio.section("webui").get("pages") or {}).get("packages") or []
    except Exception:  # noqa: BLE001 - a broken config adds nothing
        return set()
    if not isinstance(raw, list):
        return set()
    return {canonicalize_name(n) for n in raw if isinstance(n, str) and n.strip()}


def discover() -> list[Found]:
    """Every ``controlpanel.json`` in an installed OVOS package, and in the
    distribution's own packages (:func:`own_packages`)."""
    from ovos_webui.pypi import classify
    out: list[Found] = []
    seen: set[str] = set()
    own = own_packages()
    try:
        dists = list(metadata.distributions())
    except Exception as e:  # noqa: BLE001 - broken metadata must not stop the panel
        LOG.warning("could not read the installed packages: %s", e)
        return out
    from packaging.utils import canonicalize_name
    for dist in dists:
        # a wheel may name itself ovos_tts_plugin_server: the same package
        name = canonicalize_name((dist.metadata.get("Name") or "").strip())
        # an OVOS package by its name, one the panel brings a page for
        # (ovos-PHAL-sensors is named like neither a skill nor a plugin), or
        # one that plugs into OVOS by an entry point under another name (a
        # library that brings a pipeline plugin, as ovos-teacher-core does)
        if not name or name in seen or (classify(name) is None and not (BUNDLED / name).is_dir()
                                         and name not in own and not _plugs_into_ovos(dist)):
            continue
        seen.add(name)
        for top in _tops(dist):
            root = _package_dir(top)
            path = root / FILE if root else None
            if path is None or not path.is_file():
                continue
            data = _read(path)
            if data is None:
                continue
            out.append(Found(name, dist.version or "?", top, root, data))
            out.extend(Found(name, dist.version or "?", top, root, more, file=file)
                       for file, more in more_pages(root, data, name))
            break
        else:
            found = _bundled(name, dist.version or "", _tops(dist)) \
                or plugin_page(name, dist.version or "", _tops(dist)) \
                or skill_page(name, dist.version or "", _tops(dist), dist)
            if found is not None:
                out.append(found)
    return out


def _read(path: Path) -> dict | DescribedError | None:
    """A description file: its data, an error to show for it, or None when
    it is too large to read at all."""
    raw = path.read_bytes()
    if len(raw) > MAX_FILE:
        LOG.warning("%s is too large", path)
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        return DescribedError(f"{path.name} is not JSON: {e}")


def more_pages(root: Path, data: Any, package: str) -> list[tuple[str, dict | DescribedError]]:
    """The package's other pages: ``"pages"`` in its controlpanel.json names
    files beside it (``["controlpanel-guardian.json"]``), each a page of its
    own in the same format, with the same ``locale/`` and pictures. An older
    panel passes the key by and shows the first page only. A name that isn't
    such a file is skipped and named in the log; a file that isn't a page is
    left out like any broken page, and named on the About page."""
    names = data.get("pages") if isinstance(data, dict) else None
    if names is None:
        return []
    if not isinstance(names, list):
        LOG.warning("%s: pages must be a list of file names", package)
        return []
    out: list[tuple[str, dict | DescribedError]] = []
    seen: set[str] = set()
    for n in names[:MORE_PAGES]:
        if not isinstance(n, str) or not _MORE_RE.match(n) or n in seen:
            LOG.warning("%s: %r is not one of its pages (controlpanel-<name>.json)", package, n)
            continue
        seen.add(n)
        path = root / n
        if not path.is_file():
            out.append((n, DescribedError(f"{n} is named in pages but not there")))
            continue
        more = _read(path)
        if more is None:
            continue
        if isinstance(more, dict) and "pages" in more:
            more = DescribedError(f"{n}: only controlpanel.json names the package's pages")
        out.append((n, more))
    if len(names) > MORE_PAGES:
        LOG.warning("%s: only the first %d of its pages are read", package, MORE_PAGES)
    return out


#: Descriptions the panel brings for packages that have none of their own:
#: bundled/<package name>/controlpanel.json, with its locale/ and icon.
BUNDLED = Path(__file__).resolve().parent / "bundled"


def _bundled(name: str, version: str, tops: list[str]) -> Found | None:
    """The panel's description of ``name``, if it has one for this version.
    The file says what it is for: ``"for": "ovos-skill-weather>=1.0,<2"``.
    A version it was not written for gets no page, rather than one that
    writes the wrong keys."""
    from packaging.requirements import InvalidRequirement, Requirement
    from packaging.utils import canonicalize_name
    from packaging.version import InvalidVersion

    root = BUNDLED / canonicalize_name(name)
    path = root / FILE
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        req = Requirement(str(data.get("for") or ""))
    except (OSError, ValueError, InvalidRequirement) as e:
        LOG.warning("the panel's description of %s cannot be used: %s", name, e)
        return None
    if canonicalize_name(req.name) != canonicalize_name(name):
        LOG.warning("the panel's description of %s is for %s", name, req.name)
        return None
    try:
        if req.specifier and not req.specifier.contains(version, prereleases=True):
            LOG.info("the panel's description of %s is for %s, not %s", name, req.specifier, version)
            return None
    except InvalidVersion:
        return None
    return Found(name, version or "?", tops[0] if tops else "", root, data, by_panel=True)


#: The strings of the page the panel makes for a voice or listener plugin
#: that has no description at all
PLUGIN_PAGE = BUNDLED / "_plugin"
_PREFIXES = ("ovos-", "neon-", "mycroft-")


def plugin_page(name: str, version: str, tops: list[str]) -> Found | None:
    """A page for a TTS or STT plugin with no description of its own and none
    from the panel: what every plugin of its kind has (whether it is the one
    in use or the fallback, buttons to make it so, and for a voice a sentence
    to hear it), and nothing that needs to know its settings."""
    modules = plugin_modules(name)
    if len(modules.get("provider") or ()) == 1 and not any(modules.get(k) for k in MODULE_KINDS):
        return _provider_page(name, version, tops)
    kinds = [k for k in MODULE_KINDS if len(modules.get(k) or ()) == 1]
    if not kinds or any(len(modules.get(k) or ()) > 1 for k in MODULE_KINDS):
        return None
    slug = name
    for p in _PREFIXES:
        slug = slug.removeprefix(p)
    for k in MODULE_KINDS:
        slug = slug.removeprefix(f"{k}-plugin-").removeprefix(f"plugin-{k}-")
    words = [w for w in slug.split("-") if w]
    label = _label_for(slug) or name
    pid = slug if any(k in words for k in kinds) else f"{slug}-{kinds[0]}"
    pid = re.sub(r"[^a-z0-9-]", "-", pid.lower()).strip("-")[:60] or "plugin"
    blocks: list[dict] = []
    for k in kinds:
        blocks += [{"type": "text", "text": f"plugin.{k}.intro"}, {"type": "module", "kind": k}]
    data = {"controlpanel": 1, "id": pid, "path": "/" + pid,
            "title": {"key": f"plugin.{pid}.title", "en": label},
            "group": "voice", "order": 90, "bus": f"ovos.{pid}.", "blocks": blocks}
    return Found(name, version or "?", tops[0] if tops else "", PLUGIN_PAGE, data, by_panel=True)


#: The group the settings pages the panel makes for skills go in, folded with
#: the advanced groups so a device with many skills keeps a short menu
SKILL_GROUP = {"id": "skill-settings", "title": {"key": "skill.settings.group", "label": "Skill settings"},
               "order": 45, "level": "advanced"}
#: settingsmeta's field types as the format's
_META_TYPES = {"text": "text", "email": "text", "password": "password", "checkbox": "checkbox",
               "number": "number", "select": "select"}


def _skill_id_of(dist: metadata.Distribution) -> str | None:
    """The skill a package registers, if exactly one: its entry point's name."""
    from ovos_webui.skillinfo import SKILL_GROUPS
    try:
        names = {ep.name for ep in dist.entry_points if ep.group in SKILL_GROUPS}
    except Exception:  # noqa: BLE001
        return None
    return names.pop() if len(names) == 1 else None


def _settingsmeta(skill_id: str, tops: list[str]) -> dict | None:
    """The skill's settingsmeta, from its settings folder or its package,
    read without importing the skill."""
    import yaml

    from ovos_webui import skillsio
    places: list[Path] = []
    try:
        places.append(skillsio.skills_root() / skillsio.validate_skill_id(skill_id))
    except ValueError:
        return None
    places += [d for d in (_package_dir(t) for t in tops) if d is not None]
    for folder in places:
        for leaf in ("settingsmeta.json", "settingsmeta.yaml", "settingsmeta.yml"):
            path = folder / leaf
            if not path.is_file():
                continue
            try:
                text = path.read_text(encoding="utf-8")
                data = json.loads(text) if leaf.endswith(".json") else yaml.safe_load(text)
            except (OSError, ValueError, yaml.YAMLError):
                continue
            if isinstance(data, dict) and isinstance(data.get("skillMetadata"), dict):
                return data
    return None


def skill_page(name: str, version: str, tops: list[str], dist: metadata.Distribution) -> Found | None:
    """A settings page for a skill that describes its settings in
    settingsmeta and has no page of its own: one form per section, saved in
    its ``settings.json`` – the form the Skills page shows, as a described
    page, so a device's own screen draws it too.

    The texts are the skill's own, as the Skills page reads them: its
    ``locale/<lang>/controlpanel.json`` by the field's name
    (``settings.<field>``, ``.hint``, ``.option.<value>``,
    ``settings.section.<name>``), then settingsmeta's. Keys are global, so
    they become the page's own (``<page>.f1``…) and two skills never share
    one. A field whose name the format cannot carry stays on the Skills page."""
    from ovos_webui.skillsio import _options
    skill_id = _skill_id_of(dist)
    if not skill_id:
        return None
    meta = _settingsmeta(skill_id, tops)
    if meta is None:
        return None
    slug = name
    for p in _PREFIXES:
        slug = slug.removeprefix(p)
    slug = slug.removeprefix("skill-")
    pid = re.sub(r"[^a-z0-9-]", "-", ("skill-" + slug).lower()).strip("-")[:40].strip("-")
    root = next((d for d in (_package_dir(t) for t in tops) if d is not None), None)
    theirs = strings(root) if root is not None else {}
    rename: dict[str, str] = {}    # the skill's key: the page's
    blocks: list[dict] = [{"type": "text", "text": "skill.settings.intro"}]
    left_out = False
    n = 0
    for k, section in enumerate((meta["skillMetadata"].get("sections") or [])[:20]):
        if not isinstance(section, dict):
            continue
        sname = str(section.get("name") or "")
        head: dict | None = None
        if sname:
            rename["settings.section." + sname] = f"{pid}.s{k}"
            head = {"key": f"{pid}.s{k}", "en": sname[:500]}
        fields: list[dict] = []

        def put(block: dict) -> None:
            # the section's heading goes on its first block
            nonlocal head
            if head is not None:
                block["heading"], head = head, None
            blocks.append(block)

        for f in section.get("fields") or []:
            if not isinstance(f, dict):
                continue
            fname = str(f.get("name") or "")
            kind = str(f.get("type") or "text")
            n += 1
            key = f"{pid}.f{n}"
            if kind == "label":
                # a note between the fields: a text block of its own
                if fields:
                    put({"type": "form", "save": {"settings": True}, "fields": fields})
                    fields = []
                if fname:
                    rename["settings." + fname] = key
                # settingsmeta's notes were written for Mycroft's web page and
                # may hold markup; a described page shows text
                note = re.sub(r"<[^>]*>", "", str(f.get("label") or "")).strip()
                if note:
                    put({"type": "text", "text": {"key": key, "en": note[:500]}})
                continue
            if kind not in _META_TYPES or not _FIELD_RE.match(fname):
                left_out = True
                continue
            rename["settings." + fname] = key
            rename[f"settings.{fname}.hint"] = key + ".hint"
            field: dict[str, Any] = {"name": fname, "type": _META_TYPES[kind],
                                     "label": {"key": key, "en": str(f.get("label") or fname)[:500]}}
            if any(f"settings.{fname}.hint" in t for t in theirs.values()):
                field["hint"] = key + ".hint"
            if f.get("value") not in (None, ""):
                field["default"] = f["value"]
            if kind == "select":
                options = []
                for j, (label, value) in enumerate(_options(f.get("options"))[:100]):
                    rename[f"settings.{fname}.option.{value}"] = f"{key}.o{j}"
                    options.append({"value": value, "label": {"key": f"{key}.o{j}", "en": str(label)[:500]}})
                if not options:
                    left_out = True
                    continue
                field["options"] = options
            fields.append(field)
        if fields:
            put({"type": "form", "save": {"settings": True}, "fields": fields})
    if not any(b["type"] == "form" for b in blocks):
        return None
    if left_out:
        blocks.append({"type": "text", "text": "skill.settings.more"})
    title = _label_for(slug) or name
    data = {"controlpanel": 1, "id": pid, "path": "/" + pid,
            "title": {"key": f"{pid}.title", "en": title},
            "group": SKILL_GROUP["id"], "groups": [SKILL_GROUP], "bus": f"ovos.{pid}.", "blocks": blocks}
    # the panel's words for every such page, then the skill's own under the page's keys
    page_strings: dict[str, dict[str, str]] = {lang: dict(t) for lang, t in strings(PLUGIN_PAGE).items()}
    for lang, table in theirs.items():
        mine = page_strings.setdefault(lang, {})
        for old, new in rename.items():
            if table.get(old):
                mine[new] = table[old]
    return Found(name, version or "?", tops[0] if tops else "", root or PLUGIN_PAGE, data,
                 by_panel=True, strings=page_strings)


def _label_for(slug: str) -> str:
    words = [w for w in slug.split("-") if w]
    return " ".join(w.upper() if w in MODULE_KINDS else w[:1].upper() + w[1:] for w in words)


def _provider_page(name: str, version: str, tops: list[str]) -> Found:
    """A media provider's page: whether the assistant searches it, and a
    switch; in the Library group, beside Media."""
    slug = name
    for p in _PREFIXES:
        slug = slug.removeprefix(p)
    slug = slug.removeprefix("media-provider-").removeprefix("provider-")
    pid = re.sub(r"[^a-z0-9-]", "-", ("media-" + slug).lower()).strip("-")[:60]
    data = {"controlpanel": 1, "id": pid, "path": "/" + pid,
            "title": {"key": f"plugin.{pid}.title", "en": _label_for(slug) or name},
            "group": "library", "order": 20, "bus": f"ovos.{pid}.",
            "blocks": [{"type": "text", "text": "plugin.provider.intro"}, {"type": "provider"}]}
    return Found(name, version or "?", tops[0] if tops else "", PLUGIN_PAGE, data, by_panel=True)


# ── checking a file ──────────────────────────────────────────────────────────
#: Where a plugin's own settings are in mycroft.conf, by its entry point's group
_CONFIG_PLACES = {"opm.tts": "tts", "mycroft.plugin.tts": "tts", "opm.stt": "stt",
                  "mycroft.plugin.stt": "stt", "opm.phal": "PHAL", "opm.phal.admin": "PHAL",
                  "opm.media.provider": "media_providers",
                  # a pipeline plugin reads intents.<its id>, as ovos-core
                  # hands it (intents.ovos-teacher-pipeline)
                  "opm.pipeline": "intents"}
#: A media provider's entry point group
PROVIDER_GROUP = "opm.media.provider"
#: The OCP pipeline's own media_providers, which it reads instead of the
#: top-level one when it has it
PIPELINE_PROVIDERS = ["intents", "ovos-ocp-pipeline-plugin", "media_providers"]


def providers_place(config: dict | None = None) -> list[str]:
    """Where the media providers' settings are read from: the OCP pipeline
    hands them its own ``media_providers`` when it has one, and otherwise
    the plugin manager reads the top-level ``media_providers``. A page says
    ``media_providers.<name>``; the panel reads and writes it here."""
    if config is None:
        from ovos_webui import configio
        config = configio.read_merged_config()
    node: Any = config
    for key in PIPELINE_PROVIDERS:
        node = node.get(key) if isinstance(node, dict) else None
    return list(PIPELINE_PROVIDERS) if isinstance(node, dict) else ["media_providers"]


def config_path(path: str) -> list[str]:
    """A page's place in mycroft.conf as keys, with ``media_providers.``
    moved to where the providers' settings are read from."""
    keys = path.split(".")
    if keys[0] == "media_providers":
        return providers_place() + keys[1:]
    return keys


def _transformer_places() -> dict[str, str]:
    """A transformer's own place is the section its service loads it from:
    the same table the Transformers page orders them by (transformcfg)."""
    from ovos_webui.transformcfg import CHAINS
    return {group: section for section, chain in CHAINS.items() for group in chain["groups"]}

def config_roots(package: str) -> list[str]:
    """A package's own places in mycroft.conf: PHAL.<package>, and the
    section its plugins read: tts.<module>, stt.<module>, PHAL.<name>,
    audio_transformers.<name> and the other transformer sections.
    Never the choice of module itself (tts.module), only the plugin's own."""
    roots = ["PHAL." + package]
    try:
        eps = metadata.distribution(package).entry_points
    except Exception:  # noqa: BLE001 - only the default then
        return roots
    places = dict(_CONFIG_PLACES, **_transformer_places())
    for ep in eps:
        place = places.get(ep.group)
        if place and _CONFIG_RE.match(f"{place}.{ep.name}"):
            roots.append(f"{place}.{ep.name}")
    return list(dict.fromkeys(roots))


#: The kinds of plugin a page can make the one in use (a "module" block)
MODULE_KINDS = {"tts": ("opm.tts", "mycroft.plugin.tts"), "stt": ("opm.stt", "mycroft.plugin.stt"),
                "ww": ("opm.wake_word", "mycroft.plugin.wake_word")}


def plugin_modules(package: str) -> dict[str, list[str]]:
    """The TTS and STT modules a package brings, by kind: their entry point
    names, which are what mycroft.conf calls them (tts.module); and under
    ``provider`` the media providers it brings (media_providers.<name>)."""
    out: dict[str, list[str]] = {}
    try:
        eps = metadata.distribution(package).entry_points
    except Exception:  # noqa: BLE001 - none then
        return out
    for kind, groups in dict(MODULE_KINDS, provider=(PROVIDER_GROUP,)).items():
        names = sorted(_plugin_names(package, eps, groups))
        if names:
            out[kind] = names
    return out


def _by_plugin(eps, groups) -> dict[str, list[str]]:
    """Entry point names by the class they load: a plugin registered under
    two names (ovos-precise-lite and ovos-ww-plugin-precise-lite) is one."""
    found: dict[str, list[str]] = {}
    for ep in eps:
        if ep.group in groups and _CONFIG_RE.match(ep.name):
            # what it loads; an entry point that says nothing is its own plugin
            key = (getattr(ep, "value", "") or "").strip() or "name:" + ep.name
            found.setdefault(key, [])
            if ep.name not in found[key]:
                found[key].append(ep.name)
    return found


def _plugin_names(package: str, eps, groups) -> set[str]:
    """One name per plugin: its package's own name when it is one of them,
    else the first in order."""
    out = set()
    for names in _by_plugin(eps, groups).values():
        out.add(package if package in names else sorted(names)[0])
    return out


def plugin_aliases(package: str, kind: str, name: str) -> list[str]:
    """Every name ``name`` is also registered under, itself first: what
    mycroft.conf may call the same plugin."""
    groups = dict(MODULE_KINDS, provider=(PROVIDER_GROUP,)).get(kind, ())
    try:
        eps = metadata.distribution(package).entry_points
    except Exception:  # noqa: BLE001
        return [name]
    for names in _by_plugin(eps, groups).values():
        if name in names:
            return [name] + sorted(n for n in names if n != name)
    return [name]


#: What a TTS plugin says about its voices, per (module, version): read in a
#: process of its own, since it is the plugin's code, and kept.
_VOICES: dict[tuple[str, str], dict[str, list]] = {}
VOICES_TIMEOUT = 30
_VOICES_CODE = (
    "import json, sys\n"
    "from importlib import metadata\n"
    "name = sys.argv[1] + '.config'\n"
    "found = None\n"
    "for group in ('opm.tts.config', 'mycroft.plugin.tts.config'):\n"
    "    for ep in metadata.entry_points(group=group):\n"
    "        if found is None and ep.name == name:\n"
    "            found = ep.load()\n"
    "print(json.dumps(found if isinstance(found, dict) else {}, default=str))\n")


def plugin_voices(module: str, version: str, lang: str) -> list[dict[str, str]]:
    """The voices a TTS plugin offers for ``lang`` (the language, any
    country): its own list (the ``<module>.config`` entry point, under the
    plugin manager's group or the older Mycroft one), read in a separate
    process with a time limit, so the plugin's code never runs in the panel.
    Nothing when it says nothing or takes too long."""
    import subprocess
    import sys

    key = (module, version)
    if key not in _VOICES:
        found: dict[str, list] = {}
        try:
            done = subprocess.run([sys.executable, "-c", _VOICES_CODE, module], capture_output=True,
                                  text=True, timeout=VOICES_TIMEOUT, check=False)
            data = json.loads(done.stdout.strip().splitlines()[-1]) if done.returncode == 0 and done.stdout else {}
            if isinstance(data, dict):
                found = {str(k): v for k, v in data.items() if isinstance(v, list)}
        except (subprocess.SubprocessError, OSError, ValueError, IndexError) as e:
            LOG.info("no voices read from %s: %s", module, e)
        _VOICES[key] = found
    base = (lang or "en").replace("_", "-").lower().split("-")[0]
    full = (lang or "").replace("_", "-").lower()
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    # the language with its own country first, then the others
    for code in sorted(_VOICES[key], key=lambda c: (c.lower() != full, c)):
        if code.replace("_", "-").lower().split("-")[0] != base:
            continue
        for cfg in _VOICES[key][code]:
            if isinstance(cfg, dict) and "voice" not in cfg and len(cfg) == 1 \
                    and isinstance(next(iter(cfg.values())), dict):
                cfg = next(iter(cfg.values()))      # Piper: {"alan-low": {"voice": "alan-low", ...}}
            voice = cfg.get("voice") if isinstance(cfg, dict) else None
            if not isinstance(voice, str) or not voice or voice in seen or len(voice) > 200:
                continue
            seen.add(voice)
            meta = cfg.get("meta") if isinstance(cfg.get("meta"), dict) else {}
            name = cfg.get("display_name") or meta.get("display_name") or voice
            out.append({"value": voice, "label": str(name)[:120]})
    return out


def is_key(raw: Any) -> bool:
    """Whether a text is a label's key (``books.title``)."""
    return isinstance(raw, str) and bool(_KEY_RE.match(raw))


def _label(raw: Any, where: str) -> dict[str, str]:
    """A label is a key, or a key with its English text."""
    if isinstance(raw, str) and _KEY_RE.match(raw):
        return {"key": raw}
    if isinstance(raw, dict) and isinstance(raw.get("key"), str) and _KEY_RE.match(raw["key"]):
        out = {"key": raw["key"]}
        if isinstance(raw.get("en"), str):
            out["en"] = raw["en"][:500]
        return out
    raise DescribedError(f"{where}: not a label: {raw!r}")


def _field_name(raw: Any, where: str) -> str:
    if not isinstance(raw, str) or not _FIELD_RE.match(raw):
        raise DescribedError(f"{where}: not a field name: {raw!r}")
    return raw


def _path(raw: Any, where: str) -> str:
    if not isinstance(raw, str) or not _PATH_RE.match(raw):
        raise DescribedError(f"{where}: not a field: {raw!r}")
    return raw


def _when(raw: Any, where: str) -> str | None:
    """A condition: a field that is true, or "!field" for false."""
    if raw is None:
        return None
    if isinstance(raw, str) and _PATH_RE.match(raw.lstrip("!")):
        return raw
    raise DescribedError(f"{where}: not a condition: {raw!r}")


class _Checker:
    def __init__(self, data: dict, package: str, by_panel: bool = False, own: bool = False):
        self.data = data
        self.package = package
        # a page the panel brings may name the messages a plugin already
        # answers, under any prefix (ovos.phal., enclosure.): the file is the
        # panel's, read in its review, never a package's own
        self.messages: frozenset[str] = frozenset()
        named = data.get("messages")
        if named is not None:
            if not by_panel:
                raise DescribedError("only a page the panel brings may name other messages")
            if not isinstance(named, list) or not named or len(named) > MAX_MESSAGES \
                    or not all(isinstance(m, str) and _MSG_RE.match(m) for m in named):
                raise DescribedError(f"messages must be a list of up to {MAX_MESSAGES} message types")
            self.messages = frozenset(named)
        self.prefix = data.get("bus")
        if self.prefix is None and self.messages:
            return
        # the panel's own pages, and only they, use its own prefix: answered in the panel (answer_here)
        mine = own and isinstance(self.prefix, str) and self.prefix.startswith(OWN_BUS)
        if not isinstance(self.prefix, str) or not _BUS_RE.match(self.prefix) \
                or (self.prefix.startswith(RESERVED_BUS) and not mine):
            raise DescribedError(f"bus must be the page's own prefix, like 'ovos.jamband.', "
                                 f"not {self.prefix!r}")

    refs: dict[str, dict]

    def message(self, raw: Any, where: str) -> str:
        if isinstance(raw, str) and raw in self.messages:
            return raw
        if not isinstance(raw, str) or not _MSG_RE.match(raw) or not self.prefix \
                or not raw.startswith(self.prefix):
            raise DescribedError(f"{where}: {raw!r} is not one of the page's messages "
                                 f"(they start with {self.prefix})")
        return raw

    def action(self, raw: Any, where: str, row: bool) -> dict:
        if not isinstance(raw, dict):
            raise DescribedError(f"{where}: not an action")
        out: dict[str, Any] = {"label": _label(raw.get("label"), where), "row": row}
        if raw.get("download"):
            out["download"] = self.message(raw["download"], where)
            spec = raw.get("file") or {}
            kind = spec.get("type")
            if kind not in DOWNLOAD_TYPES:
                raise DescribedError(f"{where}: a download is one of {sorted(DOWNLOAD_TYPES)}")
            out["file"] = {"data": _field_name(spec.get("data", "data"), where),
                           "name": str(spec.get("name") or "download")[:200], "type": kind}
            out["privileged"] = bool(raw.get("privileged", False))
            if raw.get("lock") is not None:
                # locked with a passphrase in the browser before it is saved; the device never sees it
                if raw["lock"] not in LOCKS:
                    raise DescribedError(f"{where}: lock is one of {list(LOCKS)}")
                out["lock"] = raw["lock"]
        else:
            out["send"] = self.message(raw.get("send"), where)
            out["privileged"] = bool(raw.get("privileged", True))
            if raw.get("answer") is False:
                # sent and done: the skill or plugin does not answer it
                out["answer"] = False
            if raw.get("data") is not None:
                # what the button always sends (a test sound, a choice)
                if not isinstance(raw["data"], dict) or len(json.dumps(raw["data"])) > MAX_DATA:
                    raise DescribedError(f"{where}: data must be a small object")
                out["data"] = raw["data"]
            if raw.get("open") is not None:
                # the answer's field holding an address the browser opens
                # beside the panel: a login elsewhere, an editor on another port
                if out.get("answer") is False:
                    raise DescribedError(f"{where}: open needs an answer to open")
                out["open"] = _path(raw["open"], where)
        if raw.get("host") is not None:
            # the name the panel was opened by goes along as "host", for a
            # link the reader's other devices can open (a pairing QR code)
            if not isinstance(raw["host"], bool):
                raise DescribedError(f"{where}: host is true or false")
            if raw["host"]:
                out["host"] = True
        out["when"] = _when(raw.get("when"), where)
        if raw.get("done") is not None:
            # what is said once it is sent: "the device is wiping now"
            out["done"] = _label(raw["done"], where)
        confirm = raw.get("confirm")
        typed = raw.get("confirm_text")
        if typed is not None:
            # a word the reader must type first, for what cannot be undone
            if not isinstance(typed, str) or not _TYPED_RE.match(typed) or confirm is None:
                raise DescribedError(f"{where}: confirm_text is a word to type, with a confirm label that asks for it")
            out["confirm_text"] = typed
        if confirm is not None:
            out["confirm"] = _label(confirm, where)
        elif any(w in (out.get("send") or "").lower() for w in DESTRUCTIVE):
            out["confirm"] = {"key": "common.sure"}
        return out

    def field(self, raw: Any, where: str) -> dict:
        if not isinstance(raw, dict):
            raise DescribedError(f"{where}: not a field")
        kind = raw.get("type", "text")
        if kind not in FIELD_TYPES:
            raise DescribedError(f"{where}: a field is one of {sorted(FIELD_TYPES)}")
        out: dict[str, Any] = {"name": _field_name(raw.get("name"), where), "type": kind,
                               "label": _label(raw.get("label"), where)}
        if raw.get("hint") is not None:
            out["hint"] = _label(raw["hint"], where)
        for num in ("min", "max", "step"):
            if num in raw:
                if not isinstance(raw[num], (int, float)) or isinstance(raw[num], bool):
                    raise DescribedError(f"{where}: {num} must be a number")
                out[num] = raw[num]
        out["max_length"] = min(int(raw.get("max_length", 300)), MAX_VALUE)
        out["required"] = bool(raw.get("required", False))
        if "default" in raw:
            # a value equal to it leaves the setting out of the file
            out["default"] = raw["default"]
        if raw.get("show_when") is not None:
            cond = raw["show_when"]
            if not isinstance(cond, dict) or len(cond) != 1:
                raise DescribedError(f"{where}: show_when is one field and its value")
            name, value = next(iter(cond.items()))
            out["show_when"] = {"field": _field_name(name, where), "value": value}
        if kind == "checkbox" and ("on" in raw or "off" in raw):
            # a setting that is not true/false: ["*"] when ticked, [] when not
            out["on"], out["off"] = raw.get("on", True), raw.get("off", False)
        if kind == "select":
            if raw.get("options_from"):
                src = raw["options_from"]
                out["options_from"] = {"query": self.message(src.get("query"), where),
                                       "items": _path(src.get("items", "options"), where),
                                       "value": _field_name(src.get("value", "value"), where),
                                       "label": _field_name(src.get("label", "label"), where)}
            if raw.get("voices"):
                # the voices the page's TTS plugin offers for the language
                if raw["voices"] is not True or not (getattr(self, "modules", None) or {}).get("tts"):
                    raise DescribedError(f"{where}: voices is true, on a page of a TTS plugin")
                out["voices"] = self.modules["tts"][0]
            options = raw.get("options") or []
            if not isinstance(options, list):
                raise DescribedError(f"{where}: options must be a list")
            out["options"] = [{"value": str(o.get("value"))[:200], "label": _label(o.get("label"), where)}
                              for o in options if isinstance(o, dict)]
            if not out["options"] and "options_from" not in out and "voices" not in out:
                raise DescribedError(f"{where}: a select needs options")
        return out

    def block(self, raw: Any, n: int) -> dict:
        """One block. ``"advanced": true`` folds it away with the page's
        other advanced blocks, under Advanced at the foot of the page – the
        simple part on top, the complete part one tap away. A list with
        ``"hide_empty": true`` is not shown while it has no rows."""
        out = self._block(raw, n)
        if isinstance(raw, dict) and out.get("type") != "unknown":
            for key in ("advanced", "hide_empty"):
                if raw.get(key) is not None and not isinstance(raw[key], bool):
                    raise DescribedError(f"block {n + 1}: {key} is true or false")
            if raw.get("advanced"):
                out["advanced"] = True
            if raw.get("hide_empty") and out.get("type") == "list":
                out["hide_empty"] = True
        return out

    def _packages(self, raw: dict, out: dict, where: str) -> dict:
        """Packages that go well with this one, which the panel can install.
        The page's own answer says which to offer now; the panel shows only
        those the file names, and installs no other. It is drawn as a list,
        so another user interface needs no part of its own for it."""
        names = raw.get("packages")
        if not isinstance(names, list) or not names or len(names) > MAX_PACKAGES \
                or not all(isinstance(n, str) and _PACKAGE_RE.fullmatch(n) for n in names):
            raise DescribedError(f"{where}: packages is a list of up to {MAX_PACKAGES} package names")
        act = {"label": _label(raw.get("label", {"key": "common.install", "en": "Install"}), where), "row": True,
               "privileged": True, "when": None, "install": True, "ref": out["ref"] + ".a0",
               "done": {"key": "common.installing", "en": "Installing …"}}
        out.update(type="list", query=self.message(raw.get("query"), where), items="items", key="package",
                   title="{name}", text="{text}", hide_empty=True, packages=list(names), actions=[act])
        if raw.get("heading") is not None:
            out["heading"] = _label(raw["heading"], where)
        self.refs[out["ref"]] = {"kind": "query", "block": out}
        self.refs[act["ref"]] = {"kind": "action", "block": out, **act}
        return out

    def job_of(self, packages: list[str]) -> dict:
        """How an install of one of them is going, on the same page."""
        out = {"type": "job", "ref": "job", "query": JOB_QUERY, "packages": packages}
        self.refs["job"] = {"kind": "query", "block": out}
        return out

    def _block(self, raw: Any, n: int) -> dict:
        where = f"block {n + 1}"
        if not isinstance(raw, dict):
            raise DescribedError(f"{where}: not a block")
        kind = raw.get("type")
        ref = f"b{n}"
        out: dict[str, Any] = {"type": kind, "ref": ref}
        if kind not in BLOCKS:
            # a newer panel's block: shown as such, the rest still works
            out["type"] = "unknown"
            out["was"] = str(kind)[:40]
            return out
        if kind == "packages":
            return self._packages(raw, out, where)
        if kind == "text":
            if raw.get("steps") is not None:
                steps = raw["steps"]
                if not isinstance(steps, list) or not steps or len(steps) > 20:
                    raise DescribedError(f"{where}: steps must be a list of up to 20 labels")
                out["steps"] = [_label(x, f"{where}.steps") for x in steps]
            if raw.get("text") is not None or "steps" not in out:
                out["text"] = _label(raw.get("text"), where)
            if raw.get("link") is not None:
                # a link under the text: more to read, the source, the release notes – http(s) only
                link = raw["link"]
                if not isinstance(link, dict) or not isinstance(link.get("url"), str) \
                        or len(link["url"]) > 500 or not _URL_RE.match(link["url"]):
                    raise DescribedError(f"{where}: link is {{\"url\": \"https://…\", \"label\": …}}")
                out["link"] = {"url": link["url"], "label": _label(link.get("label", "common.more"), f"{where}.link")}
        if kind == "list" and raw.get("listen") is not None and raw.get("query") is None:
            # a plugin that only broadcasts (a sensor's reading): the panel
            # listens and keeps the latest message of each row's key
            heard = raw["listen"]
            if not isinstance(heard, list) or not heard or len(heard) > 5:
                raise DescribedError(f"{where}: listen is a list of up to 5 messages")
            out["listen"] = [self.message(m, where) for m in heard]
            out["refresh"] = 5
        elif kind in ("status", "list", "job"):
            out["query"] = self.message(raw.get("query"), where)
        if kind == "job":
            # a long task (an install, a download) and how far it is: the
            # answer's state, text, progress and last lines (JOB_STATES); the
            # page asks again every second or two while it runs
            if raw.get("empty") is not None:
                out["empty"] = _label(raw["empty"], where)
        if kind in ("status", "list"):
            if raw.get("refresh") is not None:
                out["refresh"] = max(2, min(int(raw["refresh"]), 3600))
        if kind == "status":
            if raw.get("text") is not None:
                out["text"] = _label(raw["text"], where)
            out["show"] = _when(raw.get("show"), where)
            rows = raw.get("rows") or []
            if not isinstance(rows, list):
                raise DescribedError(f"{where}: rows must be a list")
            out["rows"] = []
            for r in rows:
                if not isinstance(r, dict):
                    continue
                row = {"value": str(r.get("value", ""))[:300], "when": _when(r.get("when"), where)}
                # a row without a label is a note across the card
                if r.get("label") is not None:
                    row["label"] = _label(r["label"], where)
                elif r.get("text") is None and not row["value"]:
                    raise DescribedError(f"{where}: a row has a label, or is a note with a text")
                # a label for the value (a hint), and one for when it is empty
                for extra in ("text", "empty"):
                    if r.get(extra) is not None:
                        row[extra] = _label(r[extra], where)
                out["rows"].append(row)
            if "text" not in out and not out["rows"]:
                raise DescribedError(f"{where}: a status has a text or rows")
        if kind == "list" and raw.get("search"):
            # a search box over the rows: what is typed goes with the query
            # as "search", and the rows are matched in the page as well
            search = raw["search"]
            out["search"] = {"placeholder": _label(search["placeholder"], where)} \
                if isinstance(search, dict) and search.get("placeholder") is not None else True
        if kind == "list":
            # a listening list's rows are what the panel heard
            out["items"] = "items" if "listen" in out else _path(raw.get("items", "items"), where)
            out["key"] = _field_name(raw.get("key", "id"), where)
            out["title"] = str(raw.get("title") or "{" + out["key"] + "}")[:200]
            if raw.get("meta") is not None:
                out["meta"] = _label(raw["meta"], where)
            if raw.get("empty") is not None:
                out["empty"] = _label(raw["empty"], where)
            if raw.get("text") is not None:
                # a row's text under its title, like the title: "{field}"
                out["text"] = str(raw["text"])[:200]
            if raw.get("picture") is not None:
                # a row's picture: the field holds a file name in the page's pictures
                if not self.data.get("pictures"):
                    raise DescribedError(f"{where}: a picture needs the page's pictures folder")
                out["picture"] = _field_name(raw["picture"], where)
            split = raw.get("split")
            if split:
                out["split"] = {"by": _field_name(split.get("by"), where),
                                "true": _label(split.get("true"), where),
                                "false": _label(split.get("false"), where)}
            flt = raw.get("filter")
            if flt:
                if not isinstance(flt, dict):
                    raise DescribedError(f"{where}: a filter is an object")
                out["filter"] = {"by": _field_name(flt.get("by"), where),
                                 "label": _label(flt.get("label"), where),
                                 "all": _label(flt.get("all", "common.all"), where)}
            rename = raw.get("rename")
            if rename:
                out["rename"] = {"field": _field_name(rename.get("field"), where),
                                 "send": self.message(rename.get("send"), where),
                                 "when": _when(rename.get("when"), where),
                                 "max_length": min(int(rename.get("max_length", 120)), 300),
                                 "privileged": bool(rename.get("privileged", True))}
                if rename.get("label") is not None:
                    out["rename"]["label"] = _label(rename["label"], where)
                self.refs[ref + ".rename"] = {"kind": "rename", "block": out, **out["rename"]}
        if kind in ("status", "list", "actions"):
            actions = raw.get("actions") or []
            if not isinstance(actions, list):
                raise DescribedError(f"{where}: actions must be a list")
            out["actions"] = []
            for j, a in enumerate(actions):
                act = self.action(a, f"{where}, action {j + 1}", row=kind == "list")
                act["ref"] = f"{ref}.a{j}"
                out["actions"].append(act)
                self.refs[act["ref"]] = {"kind": "action", "block": out, **act}
        if kind == "qr":
            # a button; the answer's field drawn as a QR code in the browser,
            # not shown as text (a pairing link, a one-time code) – unless
            # "link": true offers a link to open here or copy
            act = self.action(raw.get("action"), f"{where}, action", row=False)
            if act.get("download") or act.get("answer") is False:
                raise DescribedError(f"{where}: a qr block's action sends a message and reads its answer")
            act["ref"] = f"{ref}.a0"
            out["action"] = act
            self.refs[act["ref"]] = {"kind": "action", "block": out, **act}
            out["field"] = _path(raw.get("field", "url"), where)
            if raw.get("expires") is not None:
                # a field of the answer: seconds until the code no longer works
                out["expires"] = _field_name(raw["expires"], where)
            for extra in ("text", "note"):
                if raw.get(extra) is not None:
                    out[extra] = _label(raw[extra], where)
            if raw.get("link") is not None:
                # also the link as a link: open it here, or copy it (a PC
                # with no camera); only an https/http address is offered so
                if not isinstance(raw["link"], bool):
                    raise DescribedError(f"{where}: link is true or false")
                out["link"] = raw["link"]
        if kind == "form":
            fields = raw.get("fields") or []
            if not isinstance(fields, list) or not fields:
                raise DescribedError(f"{where}: a form needs fields")
            out["fields"] = [self.field(f, f"{where}, field {k + 1}") for k, f in enumerate(fields)]
            save = raw.get("save") or {}
            if save.get("config"):
                path = save["config"]
                roots = getattr(self, "config_roots", None) or ["PHAL." + self.package]
                if not isinstance(path, str) or not _CONFIG_RE.match(path) \
                        or not any(path == own or path.startswith(own + ".") for own in roots):
                    raise DescribedError(f"{where}: a form saves in the package's own place in "
                                         f"mycroft.conf ({', '.join(roots)}), not {path!r}")
                out["config"] = path
                if save.get("reload"):
                    out["reload"] = self.message(save["reload"], where)
            elif save.get("settings"):
                if save["settings"] is not True:
                    raise DescribedError(f"{where}: settings is true")
                if not getattr(self, "skill_id", None):
                    raise DescribedError(f"{where}: only the page of a package with one skill saves "
                                         "in that skill's settings")
                out["settings"] = self.skill_id
            elif save.get("send"):
                out["send"] = self.message(save["send"], where)
                if save.get("answer") is False:
                    # sent and done (text for the Mark-1 mouth): nothing to
                    # read, so the form starts from its defaults
                    out["answer"] = False
                elif raw.get("query") is not None:
                    out["query"] = self.message(raw.get("query"), where)
                # with no query, a form that adds something new: there is
                # nothing to read first, so it starts from its defaults
            else:
                raise DescribedError(f"{where}: a form saves with send, config or settings")
            if raw.get("show") is not None:
                # the form only while its own answer says so (join, until joined)
                if "query" not in out:
                    raise DescribedError(f"{where}: show needs the form's query, to read it from")
                out["show"] = _when(raw["show"], where)
            if save.get("label") is not None:
                # what the form's button says, where "Save" would be wrong
                out["button"] = _label(save["label"], where)["key"]
            self.refs[ref + ".form"] = {"kind": "form", "block": out}
        if kind == "module":
            # the panel's own part: whether this plugin is the one in use, to
            # make it so, and to hear it; nothing of it comes from the file
            mkind = raw.get("kind")
            if mkind not in MODULE_KINDS:
                raise DescribedError(f"{where}: kind is one of {sorted(MODULE_KINDS)}")
            names = (getattr(self, "modules", None) or {}).get(mkind) or []
            if len(names) != 1:
                raise DescribedError(f"{where}: the package brings no {mkind} plugin, or more than one")
            out["kind"] = mkind
            out["module"] = names[0]
            # the other names the same plugin is registered under count as it
            out["aliases"] = plugin_aliases(self.package, mkind, names[0])
            self.refs[ref + ".module"] = {"kind": "module", "block": out}
        if kind == "provider":
            # the panel's own part: whether the assistant searches this media
            # provider, and a switch; nothing of it comes from the file
            names = (getattr(self, "modules", None) or {}).get("provider") or []
            if len(names) != 1:
                raise DescribedError(f"{where}: the package brings no media provider, or more than one")
            out["provider"] = names[0]
            self.refs[ref + ".provider"] = {"kind": "provider", "block": out}
        if kind == "upload":
            out["send"] = self.message(raw.get("send"), where)
            accept = raw.get("accept") or []
            if not isinstance(accept, list) or not accept or len(accept) > 30 \
                    or not all(isinstance(a, str) and _EXT_RE.match(a.lower()) for a in accept):
                raise DescribedError(f"{where}: accept is a list of file endings (.pdf)")
            out["accept"] = sorted({a.lower() for a in accept})
            mb = raw.get("max_mb", 10)
            if not isinstance(mb, int) or isinstance(mb, bool) or not 1 <= mb <= MAX_UPLOAD_MB:
                raise DescribedError(f"{where}: max_mb is a whole number from 1 to {MAX_UPLOAD_MB}")
            out["max_mb"] = mb
            if raw.get("field") is not None:
                f = raw["field"]
                if not isinstance(f, dict):
                    raise DescribedError(f"{where}: the field is an object")
                out["field"] = {"name": _field_name(f.get("name"), where), "label": _label(f.get("label"), where),
                                "max_length": min(int(f.get("max_length", 200)), 300)}
            if raw.get("unlock") is not None:
                # a file locked with a passphrase (a download's lock) is opened in the browser first
                if not isinstance(raw["unlock"], bool):
                    raise DescribedError(f"{where}: unlock is true or false")
                if raw["unlock"]:
                    out["unlock"] = True
                    if LOCKED_ENDING not in out["accept"]:
                        out["accept"] = sorted({*out["accept"], LOCKED_ENDING})
            out["privileged"] = True
            self.refs[ref + ".upload"] = {"kind": "upload", "block": out}
        if kind == "choice":
            out["param"] = _field_name(raw.get("param"), where)
            options = raw.get("options") or []
            out["options"] = [{"value": str(o.get("value"))[:100], "label": _label(o.get("label"), where)}
                              for o in options if isinstance(o, dict)]
            if not out["options"]:
                raise DescribedError(f"{where}: a choice needs options")
        if kind in ("status", "list", "form", "job") and ("query" in out or "listen" in out):
            self.refs[ref] = {"kind": "query", "block": out}
        # a heading over the block ("title" for a list is its rows' title)
        heading = raw.get("heading", raw.get("title") if kind != "list" else None)
        if heading is not None:
            out["heading"] = _label(heading, where)
        return out


#: A job block's query answers with one of these states: nothing running
#: (``idle``, the block stays away unless it has an ``empty`` text), running,
#: or finished – ``done`` or ``failed`` – with a text saying how it went.
JOB_STATES = ("idle", "running", "done", "failed")


def job_answer(job: Any = None) -> dict[str, Any]:
    """The answer a ``job`` block reads, for one of the installer's jobs
    (installer.Job) or none: ``{"state", "text", "progress", "lines"}``.
    ``text`` is a string key the page knows or plain text; ``progress`` a
    number from 0 to 100, or None when it can't be told."""
    if job is None:
        return {"state": "idle"}
    d = job.as_dict() if hasattr(job, "as_dict") else dict(job)
    running = d.get("state") == "running"
    ok = d.get("returncode") == 0
    state = "running" if running else ("done" if ok else "failed")
    text = {"running": f"job.{d.get('action', 'install')}.running",
            "done": f"job.{d.get('action', 'install')}.done",
            "failed": f"job.{d.get('action', 'install')}.failed"}[state]
    return {"state": state, "text": text, "package": d.get("package", ""), "progress": None,
            "lines": [str(x)[:300] for x in (d.get("lines") or [])[-8:]],
            "restart": bool(d.get("restart_hint"))}


def check(data: Any, package: str, skill_id: str | None = None,
          config_roots: list[str] | None = None,
          modules: dict[str, list[str]] | None = None,
          by_panel: bool = False, own: bool = False) -> tuple[dict, dict[str, dict]]:
    """Check a file; return the page as the browser gets it, and the
    declarations the bus bridge goes by (ref -> what it may send).
    ``skill_id`` is the skill the package registers, if it is a skill: a
    form may then save in that skill's settings.json. ``config_roots`` are
    the package's own places in mycroft.conf (PHAL.<package> by default).
    ``by_panel``: the file is one the panel brings, which may name messages."""
    if isinstance(data, Exception):
        raise DescribedError(str(data))
    if not isinstance(data, dict):
        raise DescribedError("the file is not a JSON object")
    if data.get("controlpanel") not in VERSIONS:
        raise DescribedError(f"written for format {data.get('controlpanel')!r}; "
                             f"this panel draws {sorted(VERSIONS)}")
    checker = _Checker(data, package, by_panel, own)
    checker.refs = {}
    checker.skill_id = skill_id
    checker.config_roots = config_roots
    checker.modules = modules or {}
    blocks = data.get("blocks")
    if not isinstance(blocks, list) or not blocks:
        raise DescribedError("blocks must be a list of blocks")
    page = {"id": data.get("id"), "bus": checker.prefix,
            "blocks": [checker.block(b, n) for n, b in enumerate(blocks[:50])]}
    offers = [n for n, b in enumerate(page["blocks"]) if b["type"] == "list" and "packages" in b]
    if offers:
        # under the first of them: how the install is going
        page["blocks"].insert(offers[0] + 1, checker.job_of(
            sorted({p for n in offers for p in page["blocks"][n]["packages"]})))
    params = {b["param"]: {o["value"] for o in b["options"]}
              for b in page["blocks"] if b["type"] == "choice"}
    for decl in checker.refs.values():
        decl["params"] = params
    return page, checker.refs


def strings(root: Path) -> dict[str, dict[str, str]]:
    """``locale/<lang>/controlpanel.json`` per language code (da-DK and da
    are both da). The country with the same name as the language wins
    (pt-PT over pt-BR), otherwise the first."""
    out: dict[str, dict[str, str]] = {}
    locale = root / "locale"
    if not locale.is_dir():
        return out
    folders = sorted(d for d in locale.iterdir() if d.is_dir() and _LANG_DIR.match(d.name))
    for d in sorted(folders, key=lambda d: (d.name.replace("_", "-").lower().split("-")[-1]
                                            != d.name.lower().split("-")[0].split("_")[0], d.name)):
        f = d / FILE
        if not f.is_file():
            continue
        lang = d.name.replace("_", "-").lower().split("-")[0]
        if lang in out:
            continue
        raw = f.read_bytes()
        if len(raw) > MAX_STRINGS:
            continue
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if isinstance(data, dict):
            out[lang] = {k: v for k, v in data.items() if isinstance(k, str) and isinstance(v, str)}
    return out


def english(page: dict, found: dict[str, dict[str, str]]) -> dict[str, str]:
    """The English text of every label: from locale/en, else from the file."""
    out: dict[str, str] = {}

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if "key" in node and "en" in node and isinstance(node["en"], str):
                out.setdefault(node["key"], node["en"])
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(page)
    out.update(found.get("en") or {})
    return out


#: the files a page's pictures folder serves
PICTURE_TYPES = frozenset({".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"})


def pictures(root: Path, spec: Any) -> Path | None:
    """The page's pictures: a folder in the package, served under /pages/<id>/."""
    if not spec:
        return None
    if not isinstance(spec, str) or spec.startswith("/") or "\\" in spec \
            or any(not p or p.startswith(".") for p in spec.split("/")):
        raise DescribedError(f"not a folder in the package: {spec!r}")
    path = root.joinpath(*spec.split("/"))
    if not path.is_dir():
        raise DescribedError(f"{spec} is not there")
    return path


def icon(root: Path, spec: Any) -> str | None:
    """The page's icon: an SVG file in the package, as a data: URL."""
    if not spec:
        return None
    if not isinstance(spec, str) or spec.startswith("/") or "\\" in spec \
            or any(not p or p.startswith(".") for p in spec.split("/")):
        raise DescribedError(f"not a file in the package: {spec!r}")
    path = root.joinpath(*spec.split("/"))
    if not path.is_file():
        raise DescribedError(f"{spec} is not there")
    svg = path.read_bytes()
    if b"<svg" not in svg[:512] or len(svg) > MAX_ICON:
        raise DescribedError("the icon is not a small SVG")
    if fills_its_square(svg):
        raise DescribedError(f"{spec} fills its whole square; the menu uses the icon's shape "
                             "only, so it would show as a block. A page icon is an outline on "
                             "a transparent background (docs/controlpanel-json.md)")
    return "data:image/svg+xml;base64," + base64.b64encode(svg).decode("ascii")


_VIEWBOX_RE = re.compile(rb'viewBox\s*=\s*["\']\s*([-\d.]+)[\s,]+([-\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)')
_SHAPE_RE = re.compile(rb"<(rect|circle|path|polygon|ellipse|g|use|image)\b([^>]*)>", re.S)
_ATTR_RE = re.compile(rb'\b(x|y|width|height|fill|opacity|fill-opacity)\s*=\s*["\']([^"\']*)["\']')


def fills_its_square(svg: bytes) -> bool:
    """Whether the first thing an SVG draws is a filled rectangle as large as
    the picture: an app icon with its own background. Used as a mask (the
    menu's icons take the menu's colour), that is a solid block."""
    box = _VIEWBOX_RE.search(svg)
    first = _SHAPE_RE.search(svg)
    if not box or not first or first.group(1) != b"rect":
        return False
    attrs = {k.decode(): v.decode().strip() for k, v in _ATTR_RE.findall(first.group(2))}
    if attrs.get("fill", "").lower() in ("none", "transparent") \
            or attrs.get("opacity", "1") in ("0", "0.0") or attrs.get("fill-opacity", "1") in ("0", "0.0"):
        return False
    try:
        bx, by, bw, bh = (float(v) for v in box.groups())

        def size(name: str, whole: float) -> float:
            value = attrs.get(name, "0")
            return whole * float(value[:-1]) / 100 if value.endswith("%") else float(value or 0)
        x, y = size("x", bw), size("y", bh)
        w, h = size("width", bw), size("height", bh)
    except ValueError:
        return False
    return x <= bx + 0.05 * bw and y <= by + 0.05 * bh and w >= 0.9 * bw and h >= 0.9 * bh


# ── the bus bridge: what a request may send ──────────────────────────────────
def _text(value: Any, limit: int) -> str:
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        raise DescribedError("a value must be text")
    text = str(value)
    if len(text) > limit:
        raise DescribedError("a value is too long")
    return text


def _params(decl: dict, given: Any) -> dict[str, str]:
    out = {}
    for name, value in (given or {}).items() if isinstance(given, dict) else ():
        if name == "search" and decl.get("kind") == "query" and decl["block"].get("search"):
            # what was typed in a list's search box: any text, kept short
            if not isinstance(value, str) or len(value) > 100:
                raise DescribedError("a search is a text of up to 100 characters")
            out[name] = value
            continue
        allowed = decl.get("params", {}).get(name)
        if allowed is None or str(value) not in allowed:
            raise DescribedError(f"{name} is not one of the page's choices")
        out[name] = str(value)
    return out


def message_for(refs: dict[str, dict], ref: str, body: dict) -> tuple[str, dict, dict]:
    """The bus message a request may send for ``ref``: (type, data, the
    declaration). Only what the file declared, with only the data it said."""
    decl = refs.get(ref)
    if decl is None:
        raise DescribedError("the page has no such part")
    data = _params(decl, body.get("params"))
    kind = decl["kind"]
    if kind == "query":
        return decl["block"]["query"], data, decl
    block = decl["block"]
    if kind == "action":
        if decl["row"]:
            data[block["key"]] = _text(body.get("key"), 300)
        msg = decl.get("send") or decl.get("download")
        if decl.get("data"):
            data = {**decl["data"], **data}
        return msg, data, decl
    if kind == "rename":
        data[block["key"]] = _text(body.get("key"), 300)
        data[decl["field"]] = _text(body.get("value"), decl["max_length"]).strip()
        return decl["send"], data, decl
    raise DescribedError("that part takes no message")


def form_values(decl: dict, given: Any) -> dict[str, Any]:
    """A form's values, each checked against its field."""
    if not isinstance(given, dict):
        raise DescribedError("the values must be an object")
    out: dict[str, Any] = {}
    for f in decl["block"]["fields"]:
        name = f["name"]
        if name not in given:
            continue
        value = given[name]
        kind = f["type"]
        if kind == "checkbox":
            if not isinstance(value, bool):
                raise DescribedError(f"{name} is yes or no")
            if "on" in f:
                value = f["on"] if value else f["off"]
        elif kind in ("number", "slider"):
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise DescribedError(f"{name} is a number")
            if ("min" in f and value < f["min"]) or ("max" in f and value > f["max"]):
                raise DescribedError(f"{name} is out of range")
        elif kind == "lines":
            if not isinstance(value, list) or len(value) > 200:
                raise DescribedError(f"{name} is a list")
            value = [_text(v, f["max_length"]).strip() for v in value]
            value = [v for v in value if v]
        elif kind == "time":
            # a time of day, 24-hour: "22:00", "06:30" ("" for none, unless it is required)
            value = _text(value, 20).strip()
            if value and not _TIME_RE.match(value):
                raise DescribedError(f"{name} is a time of day, as 22:00")
        elif kind == "select":
            value = _text(value, 200)
            fixed = {o["value"] for o in f.get("options") or ()}
            if fixed and "options_from" not in f and "voices" not in f and value not in fixed:
                raise DescribedError(f"{name} is not one of its options")
        else:
            value = _text(value, f["max_length"]).strip() if kind == "url" else _text(value, f["max_length"])
            if kind == "password" and value == "":
                continue    # an empty password keeps the one there is
            if kind == "url" and value:
                value = value.rstrip("/")
                if not _URL_RE.match(value):
                    raise DescribedError(f"{name} is an address that starts with http:// or https://")
        if f.get("required") and value in ("", None, []):
            raise DescribedError(f"{name} is needed")
        out[name] = value
    return out


def missing(decl: dict, values: dict, existing: Any) -> list[str]:
    """Required fields neither given now nor saved before (a password left
    empty keeps the one there is, so one is needed the first time only)."""
    existing = existing if isinstance(existing, dict) else {}
    return [f["name"] for f in decl["block"]["fields"]
            if f.get("required") and f["name"] not in values and not existing.get(f["name"])]


# ── the routes a described page gets ─────────────────────────────────────────
TIMEOUT = 10.0


class Heard:
    """The latest message of each row's key, for a list that listens: what
    a plugin broadcasts and never answers (ovos-PHAL-sensors' readings)."""

    def __init__(self, block: dict):
        self.block = block
        self.rows: dict[str, dict] = {}
        self.lock = threading.Lock()
        self.bus = None

    def attach(self, bus) -> None:
        # once per bus: a new bus after a reconnect is listened to again
        if bus is None or bus is self.bus:
            return
        self.bus = bus
        for msg_type in self.block["listen"]:
            bus.on(msg_type, self.heard)

    def heard(self, message) -> None:
        data = getattr(message, "data", None)
        if not isinstance(data, dict):
            return
        key = data.get(self.block["key"])
        if not isinstance(key, (str, int)) or isinstance(key, bool) or len(str(key)) > 300:
            return
        try:
            if len(json.dumps(data)) > MAX_HEARD:
                return
        except (TypeError, ValueError):
            return
        with self.lock:
            if str(key) not in self.rows and len(self.rows) >= MAX_HEARD_ROWS:
                return
            self.rows[str(key)] = dict(data, heard=time.time())

    def answer(self) -> dict:
        with self.lock:
            rows = [self.rows[k] for k in sorted(self.rows)]
        return {"items": rows}


def _ask(r, msg_type: str, data: dict) -> dict:
    from fastapi import HTTPException
    from ovos_bus_client.message import Message

    here = ANSWERED_HERE.get(msg_type)
    if here is not None:
        # the panel's own page: answered right here
        try:
            answer = here(dict(data), r)
        except (ValueError, LookupError) as e:
            raise HTTPException(400, str(e)[:300]) from None
        answer = answer if isinstance(answer, dict) else {}
        if answer.get("error"):
            raise HTTPException(400, str(answer["error"])[:300])
        return answer
    from ovos_webui import buswait
    reply = buswait.wait_for_response(r.need_bus(), Message(msg_type, data), timeout=TIMEOUT)
    if reply is None:
        raise HTTPException(504, "the skill or plugin did not answer; is it running?")
    if isinstance(reply.data, dict) and reply.data.get("error"):
        raise HTTPException(400, str(reply.data["error"])[:300])
    return reply.data if isinstance(reply.data, dict) else {}


def _offered(block: dict, answer: dict) -> dict:
    """The answer to a ``packages`` block's query, or to the job under it:
    only what the file names."""
    names = block["packages"]
    if block["type"] == "job":
        return answer if answer.get("package") in names else {"state": "idle"}
    rows = answer.get("items")
    return {"items": [i for i in rows if isinstance(i, dict) and i.get("package") in names]
            if isinstance(rows, list) else []}


def _install(r, block: dict, package: Any) -> dict:
    """Install a package the page's file names, with the panel's installer."""
    from fastapi import HTTPException
    from ovos_webui import installer

    if package not in block["packages"]:
        raise HTTPException(400, "the page doesn't offer that package")
    try:
        job = installer.INSTALLER.install(package, bus=r.need_bus())
    except installer.InstallerBusy:
        raise HTTPException(409, "another install is still running") from None
    except (installer.UnsafePackageName, installer.InstallerUnavailable, LookupError, OSError) as e:
        raise HTTPException(400, str(e)[:300]) from None
    return job_answer(job)


def _get_in(data: Any, path: list[str]) -> Any:
    for key in path:
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def routes_for(pid: str, refs: dict[str, dict], page: dict | None = None,
               strings: dict[str, dict[str, str]] | None = None):
    """The handlers of a described page: its bus bridge. Every request names
    a part of the page (``ref``); the message and the data it may carry come
    from the file, never from the request. ``add`` puts them on routers whose
    paths are relative to the page (``/query``); :func:`mount_shared` serves
    them for every page under ``/cp/{pid}``."""
    from fastapi import Body, HTTPException, Request, Response

    def bad(e: Exception):
        return HTTPException(400, str(e))

    def act(r, body: dict, privileged: bool, host: str = "", install: bool = False) -> dict:
        try:
            msg, data, decl = message_for(refs, str(body.get("ref", "")), body)
        except DescribedError as e:
            raise bad(e) from None
        if decl.get("host"):
            # only a plain name or address, never what else a Host header says
            from ovos_webui import framing
            data["host"] = framing._hostname(host) or ""  # noqa: SLF001
        if decl["kind"] == "query" or decl.get("download"):
            raise HTTPException(400, "that part is not an action")
        if decl.get("privileged", True) and not privileged:
            raise HTTPException(403, "this needs the access token")
        if bool(decl.get("install")) != install:
            # an install has an address of its own (/act-install), so whoever
            # stands before the panel can tell it from any other button
            raise HTTPException(400, "that button installs a package: /act-install")
        if install:
            return _install(r, decl["block"], data.get("package"))
        if decl.get("answer") is False:
            from ovos_bus_client.message import Message
            r.need_bus().emit(Message(msg, data))
            return {}
        return _ask(r, msg, data)

    listening = [d for d in refs.values() if d["kind"] == "query" and "listen" in d["block"]]

    def add(r) -> None:

        if page is not None:
            @r.api.get("/page")
            def page_read(lang: str = "") -> dict[str, Any]:
                # the page as checked, for another user interface: the same
                # the panel draws, with the package's strings in that language
                code = (lang or "en").replace("_", "-").lower().split("-")[0]
                table = dict((strings or {}).get("en") or {}, **((strings or {}).get(code) or {}))
                return {"page": page, "lang": code, "strings": table}

        @r.api.post("/query")
        def query(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
            decl = refs.get(str(body.get("ref", "")))
            if decl is None or decl["kind"] not in ("query",) and not (
                    decl["kind"] == "form" and "query" in decl["block"]):
                raise HTTPException(400, "that part asks for nothing")
            if "listen" in decl["block"]:
                # the first read of the page listens for all its lists
                bus = r.need_bus()
                for d in listening:
                    d.setdefault("heard", Heard(d["block"])).attach(bus)
                return decl["heard"].answer()
            try:
                params = _params(decl, body.get("params"))
            except DescribedError as e:
                raise bad(e) from None
            answer = _ask(r, decl["block"]["query"], params)
            return _offered(decl["block"], answer) if "packages" in decl["block"] else answer

        @r.api.post("/options")
        def options(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
            decl = refs.get(str(body.get("ref", "")))
            name = body.get("field")
            if decl is None or decl["kind"] != "form":
                raise HTTPException(400, "that part has no fields")
            field_ = next((f for f in decl["block"]["fields"] if f["name"] == name), None)
            if not field_ or "options_from" not in field_:
                raise HTTPException(400, "that field has no options to ask for")
            return _ask(r, field_["options_from"]["query"], {})

        def act_locked(request: Request, body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
            return act(r, body, privileged=True, host=request.headers.get("host", ""))

        def act_open(request: Request, body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
            return act(r, body, privileged=False, host=request.headers.get("host", ""))

        def act_install(request: Request, body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
            return act(r, body, privileged=True, host=request.headers.get("host", ""), install=True)

        # this module's annotations are text; the routes need the classes themselves
        for f in (act_locked, act_open, act_install):
            f.__annotations__["request"] = Request
            f.__annotations__["body"] = dict[str, Any]
        r.privileged.post("/act")(act_locked)
        r.privileged.post("/act-install")(act_install)
        r.api.post("/act-open")(act_open)

        def download(ref: str, key: str, privileged: bool) -> Response:
            decl = refs.get(ref)
            if decl is None or not decl.get("download"):
                raise HTTPException(400, "that part is not a download")
            if decl.get("privileged") and not privileged:
                raise HTTPException(403, "this needs the access token")
            try:
                msg, data, _ = message_for(refs, ref, {"key": key})
            except DescribedError as e:
                raise bad(e) from None
            answer = _ask(r, msg, data)
            spec = decl["file"]
            try:
                raw = base64.b64decode(str(answer.get(spec["data"]) or ""), validate=True)
            except ValueError as e:
                raise HTTPException(502, "the answer carried no file") from e
            from urllib.parse import quote
            name = spec["name"]
            for k, v in answer.items():
                if isinstance(v, (str, int, float)):
                    name = name.replace("{" + k + "}", str(v))
            name = re.sub(r"[\x00-\x1f\"\\\\/]+", "_", name).strip()[:150] or "download"
            plain = re.sub(r"[^A-Za-z0-9._ -]+", "", name).strip() or "download"
            return Response(raw, media_type=spec["type"], headers={
                "Content-Disposition": f'attachment; filename="{plain}"; '
                                       f"filename*=UTF-8''{quote(name)}",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'none'"})

        @r.api.get("/download")
        def download_open(ref: str, key: str = "") -> Response:
            return download(ref, key, privileged=False)

        @r.privileged.get("/download-locked")
        def download_locked(ref: str, key: str = "") -> Response:
            return download(ref, key, privileged=True)

        @r.api.get("/form")
        def form_read(ref: str) -> dict[str, Any]:
            decl = refs.get(ref)
            if decl is None or decl["kind"] != "form":
                raise HTTPException(400, "that part is not a form")
            block = decl["block"]
            if "config" in block:
                values = r.config.user_or_merged(config_path(block["config"])) or {}
            elif "settings" in block:
                values = _read_settings(block["settings"])
            elif "query" in block:
                values = _ask(r, block["query"], {})
            else:
                values = {}
            out = {}
            for f in block["fields"]:
                value = _get_in(values, [f["name"]])
                if f["type"] == "password":
                    out[f["name"]] = {"set": bool(value)}   # never sent back
                elif value is not None:
                    out[f["name"]] = value
                elif "default" in f:
                    out[f["name"]] = f["default"]
            if block.get("show"):
                cond = block["show"]
                seen = _get_in(values, cond.lstrip("!").split("."))
                shown = isinstance(seen, dict) or bool(seen)   # as the page reads a condition
                return {"values": out, "shown": shown != cond.startswith("!")}
            return {"values": out}

        @r.privileged.post("/form")
        def form_save(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
            decl = refs.get(str(body.get("ref", "")))
            if decl is None or decl["kind"] != "form":
                raise HTTPException(400, "that part is not a form")
            try:
                values = form_values(decl, body.get("values"))
            except DescribedError as e:
                raise bad(e) from None
            block = decl["block"]
            if "config" in block:
                path = config_path(block["config"])
                lacking = missing(decl, values, r.config.user_or_merged(path))
                if lacking:
                    raise HTTPException(400, ", ".join(lacking) + " is needed")
                defaults = {f["name"]: f["default"] for f in block["fields"] if "default" in f}

                def change(user: dict) -> None:
                    node = user
                    for key in path:
                        node = node.setdefault(key, {})
                    for name, value in values.items():
                        # a default leaves the file, so it says only what was changed
                        if name in defaults and value == defaults[name]:
                            node.pop(name, None)
                        else:
                            node[name] = value

                r.config.mutate(change, bus=r.bus())
                if block.get("reload"):
                    try:
                        from ovos_bus_client.message import Message
                        section = r.config.user_or_merged(path) or {}
                        # the plugin starts again with its section as saved
                        r.need_bus().emit(Message(block["reload"], {"config": section}))
                    except HTTPException:
                        pass    # saved; the plugin reads it when it starts
                return {"ok": True}
            if "settings" in block:
                skill_id = block["settings"]
                lacking = missing(decl, values, _read_settings(skill_id))
                if lacking:
                    raise HTTPException(400, ", ".join(lacking) + " is needed")
                from ovos_webui import skillsio
                try:
                    # merged over what is there, read again right before
                    # writing: keys the form has not are kept
                    skillsio.write_settings(skill_id, values)
                except skillsio.SkillSettingsError as e:
                    raise HTTPException(400, str(e)) from None
                return {"ok": True}
            if block.get("answer") is False:
                from ovos_bus_client.message import Message
                r.need_bus().emit(Message(block["send"], values))
                return {"ok": True}
            return _ask(r, block["send"], values)

        @r.api.get("/voices")
        def voices(ref: str, field: str, lang: str = "") -> dict[str, Any]:
            decl = refs.get(ref)
            if decl is None or decl["kind"] != "form":
                raise HTTPException(400, "that part is not a form")
            f = next((x for x in decl["block"]["fields"] if x["name"] == field and x.get("voices")), None)
            if f is None:
                raise HTTPException(400, "that field has no voices")
            try:
                version = metadata.version(f["voices"])
            except Exception:  # noqa: BLE001 - the module may be named unlike its package
                version = ""
            return {"voices": plugin_voices(f["voices"], version, lang or "en")}

        def module_decl(ref: str) -> dict:
            decl = refs.get(ref)
            if decl is None or decl["kind"] != "module":
                raise HTTPException(400, "that part is not a plugin to use")
            return decl["block"]

        def wake_words(module: str, aliases: list[str]) -> dict[str, Any]:
            """The wake words (named entries in hotwords) that this plugin
            hears, and which of them is the one in use."""
            hotwords = r.config.user_or_merged(["hotwords"]) or {}
            current = r.config.user_or_merged(["listener", "wake_word"]) or ""
            names = set(aliases)
            words = sorted(name for name, spec in (hotwords.items() if isinstance(hotwords, dict) else [])
                           if isinstance(spec, dict) and spec.get("module") in names
                           and spec.get("active", True) is not False)
            return {"module": module, "words": [{"name": w, "active": w == current} for w in words],
                    "active": current in words}

        @r.api.get("/module")
        def module_read(ref: str) -> dict[str, Any]:
            block = module_decl(ref)
            names = block.get("aliases") or [block["module"]]
            if block["kind"] == "ww":
                return wake_words(block["module"], names)
            section = r.config.user_or_merged([block["kind"]]) or {}
            return {"module": block["module"],
                    "active": section.get("module") in names,
                    "fallback": section.get("fallback_module") in names}

        @r.privileged.post("/module")
        def module_use(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
            block = module_decl(str(body.get("ref", "")))
            role = body.get("as")
            if block["kind"] == "ww":
                # the wake word is chosen among the words that use this plugin,
                # as on the Voice page; nothing else is written
                word = body.get("word")
                heard = wake_words(block["module"], block.get("aliases") or [block["module"]])["words"]
                if role != "wake_word" or word not in {w["name"] for w in heard}:
                    raise HTTPException(400, "as is wake_word, with one of the words this plugin hears")

                def use_word(user: dict) -> None:
                    user.setdefault("listener", {})["wake_word"] = word

                r.config.mutate(use_word, bus=r.bus())
                return module_read(str(body["ref"]))
            if role not in ("module", "fallback_module"):
                raise HTTPException(400, "as is module or fallback_module")

            def change(user: dict) -> None:
                user.setdefault(block["kind"], {})[role] = block["module"]

            r.config.mutate(change, bus=r.bus())
            return module_read(str(body["ref"]))

        @r.privileged.post("/module/test")
        def module_test(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
            block = module_decl(str(body.get("ref", "")))
            if block["kind"] != "tts":
                raise HTTPException(400, "only a voice can be heard")
            if (r.config.user_or_merged([block["kind"], "module"]) or "") not in (block.get("aliases") or [block["module"]]):
                # what is said is said with the voice in use
                raise HTTPException(409, "it is not the voice in use")
            try:
                text = _text(body.get("text") or "", 200).strip()
                lang = _text(body.get("lang") or "", 20)
            except DescribedError as e:
                raise bad(e) from None
            if not text:
                raise HTTPException(400, "nothing to say")
            from ovos_bus_client.message import Message
            r.need_bus().emit(Message("speak", {"utterance": text, "lang": lang}))
            return {"ok": True}

        def provider_decl(ref: str) -> dict:
            decl = refs.get(ref)
            if decl is None or decl["kind"] != "provider":
                raise HTTPException(400, "that part is not a media provider")
            return decl["block"]

        @r.api.get("/provider")
        def provider_read(ref: str) -> dict[str, Any]:
            block = provider_decl(ref)
            place = providers_place()
            mine = r.config.user_or_merged(place + [block["provider"]]) or {}
            every = r.config.user_or_merged(place) or {}
            return {"provider": block["provider"],
                    "enabled": not (isinstance(mine, dict) and mine.get("enabled") is False),
                    # the pipeline's own off-switch for all of them
                    "all_off": place == PIPELINE_PROVIDERS and isinstance(every, dict)
                    and every.get("enabled") is False}

        @r.privileged.post("/provider")
        def provider_set(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
            block = provider_decl(str(body.get("ref", "")))
            on = body.get("enabled")
            if not isinstance(on, bool):
                raise HTTPException(400, "enabled is true or false")
            place = providers_place()

            def change(user: dict) -> None:
                node = user
                for key in place:
                    node = node.setdefault(key, {})
                mine = node.setdefault(block["provider"], {})
                if on:
                    # on is the default: the file says only that it was off
                    mine.pop("enabled", None)
                    if not mine:
                        node.pop(block["provider"], None)
                else:
                    mine["enabled"] = False

            r.config.mutate(change, bus=r.bus())
            return provider_read(str(body["ref"]))

        async def upload(request: Request) -> dict[str, Any]:
            from starlette.concurrency import run_in_threadpool
            form = await request.form()
            decl = refs.get(str(form.get("ref", "")))
            if decl is None or decl["kind"] != "upload":
                raise HTTPException(400, "that part is not an upload")
            block = decl["block"]
            file = form.get("file")
            if not hasattr(file, "read"):
                raise HTTPException(400, "no file was sent")
            name = upload_name(getattr(file, "filename", "") or "")
            if Path(name).suffix.lower() not in block["accept"]:
                raise HTTPException(415, "the file is not one of " + ", ".join(block["accept"]))
            blob = await file.read()
            if not blob:
                raise HTTPException(400, "the file is empty")
            if len(blob) > block["max_mb"] * 1024 * 1024:
                raise HTTPException(413, f"the file is larger than {block['max_mb']} MB")
            extra = {}
            if block.get("field"):
                f = block["field"]
                extra[f["name"]] = _text(form.get(f["name"]) or "", f["max_length"]).strip()
            return await run_in_threadpool(send_upload, r, block["send"], name, blob, extra)

        # this module's annotations are text; the route needs the class itself
        upload.__annotations__["request"] = Request
        r.privileged.post("/upload")(upload)

    return add


class _Collect:
    """Stands in for a router: keeps each handler by its method and path."""

    def __init__(self) -> None:
        self.found: dict[tuple[str, str], Any] = {}

    def _on(self, method: str, path: str):
        def keep(fn):
            self.found[(method, path)] = fn
            return fn
        return keep

    def get(self, path: str):
        return self._on("GET", path)

    def post(self, path: str):
        return self._on("POST", path)


@dataclass
class _Handlers:
    """What :func:`routes_for`'s ``add`` is given, and what it leaves."""

    api: _Collect
    privileged: _Collect
    need_bus: Any
    config: Any
    bus: Any

    def get(self, kind: str, method: str, path: str):
        return getattr(self, kind).found[(method, path)]


def _handlers(pid: str, refs: dict, page: dict | None, strings: dict | None, r) -> _Handlers:
    h = _Handlers(api=_Collect(), privileged=_Collect(), need_bus=r.need_bus,
                  config=r.config, bus=r.bus)
    routes_for(pid, refs, page, strings)(h)
    return h


def mount_shared(r, find) -> None:
    """One set of routes, ``/cp/{pid}/...``, for every described page.

    The page is looked up by its id on each request (``find(pid)`` returns
    it, or answers 404), so forty pages cost the panel the routes of one,
    and each page's handlers are made the first time it is asked. ``r`` is
    what a page's routes are given (:class:`ovos_webui.pages.Routes`): the
    routes go on its ``api`` and ``privileged`` routers, which check the
    sign in and the token as before."""
    import inspect

    made: dict[str, tuple[Any, _Handlers]] = {}
    lock = threading.Lock()

    def handlers(pid: str) -> _Handlers:
        page = find(pid)
        with lock:
            have = made.get(pid)
            if have is None or have[0] is not page:
                have = (page, _handlers(page.id, page.refs, page.described, page.strings, r))
                made[pid] = have
        return have[1]

    # every page has the same handlers; the routes are made from one of them
    sample = _handlers("x", {}, {}, {}, r)
    pid_param = inspect.Parameter("pid", inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=str)
    for kind in ("api", "privileged"):
        router = getattr(r, kind)
        for (method, path), fn in getattr(sample, kind).found.items():
            sig = inspect.signature(fn)

            def endpoint_for(kind=kind, method=method, path=path, is_async=inspect.iscoroutinefunction(fn)):
                if is_async:
                    async def endpoint(pid: str, **kw):
                        return await handlers(pid).get(kind, method, path)(**kw)
                else:
                    def endpoint(pid: str, **kw):
                        return handlers(pid).get(kind, method, path)(**kw)
                return endpoint

            endpoint = endpoint_for()
            endpoint.__signature__ = sig.replace(parameters=[pid_param, *sig.parameters.values()])
            endpoint.__annotations__ = dict(fn.__annotations__, pid=str)
            endpoint.__name__ = f"cp_{fn.__name__}"
            router.api_route("/cp/{pid}" + path, methods=[method])(endpoint)


def _read_settings(skill_id: str) -> dict:
    """A skill's settings.json; nothing when it cannot be read."""
    from ovos_webui import skillsio
    try:
        return skillsio.read_settings(skill_id)
    except (skillsio.SkillSettingsError, ValueError):
        return {}


def upload_name(name: str) -> str:
    """A file's name without folders or characters a file name cannot have."""
    import unicodedata
    name = unicodedata.normalize("NFC", name.replace("\\", "/").rsplit("/", 1)[-1]).strip()
    name = re.sub(r'[\x00-\x1f/\\:*?"<>|]+', "_", name).lstrip(".")
    return name[:180] or "file"


def send_upload(r, msg_type: str, name: str, blob: bytes, extra: dict) -> dict:
    """Send a file to the skill in parts: each message carries ``upload`` (the
    same id for every part), ``name``, ``part`` (from 0), ``parts`` and
    ``data`` (base64), and the upload's field. The answer to the last part is
    the skill's answer."""
    import uuid
    if msg_type in ANSWERED_HERE:
        # the panel's own page: the file whole, as bytes
        return _ask(r, msg_type, {"name": name, "file": blob, **extra})
    upload_id = uuid.uuid4().hex
    parts = max(1, -(-len(blob) // UPLOAD_PART))
    answer: dict = {}
    for n in range(parts):
        chunk = blob[n * UPLOAD_PART:(n + 1) * UPLOAD_PART]
        answer = _ask(r, msg_type, {"upload": upload_id, "name": name, "part": n, "parts": parts,
                                    "data": base64.b64encode(chunk).decode("ascii"), **extra})
    return answer
