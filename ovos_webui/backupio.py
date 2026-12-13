"""Make and restore a backup of the user configuration and skill settings.

Two kinds (#209):

* **Settings** – the user layer of ``mycroft.conf`` and every skill's
  ``settings.json``. The kind the panel always made.
* **Everything** – also the other text files in the user configuration
  folder, OpenVoiceOS' own data (the folders under the user's data folder whose
  names start with mycroft, ovos, openvoiceos or emkay: a skill's data, the
  teachers' learners, a sync group), and which skills and plugins are
  installed, so a restore can offer to install the missing ones. Never the
  downloads, models or caches: they are fetched or made again.

The archive names them ``config/…``, ``skills/<id>/settings.json`` and
``data/…``, with ``backup.json`` (what kind, when) and ``installed.json`` (the
packages). Restore refuses any member that would write outside those places,
so a crafted archive cannot reach the rest of the file system.

A passphrase is the page's business: it locks the archive with WebCrypto
before it is saved and unlocks it before it is sent back, so the file is the
same on every OpenVoiceOS and the device never sees the passphrase.
"""
from __future__ import annotations

import io
import json
import os
import tarfile
import threading
import time
from pathlib import Path
from typing import Any

from ovos_webui.configio import user_config_path
from ovos_webui.fsutils import (
    MAX_UPLOAD_BYTES,
    UnsafeIdentifier,
    commit_staged,
    stage_file,
    timestamp,
    validate_skill_id,
)
from ovos_webui.skillsio import SkillSettingsError, settings_path, skills_root

#: Only one restore may run at a time. A restore commits many files one by one;
#: two overlapping restores would otherwise interleave at file granularity and
#: leave a mix of both archives on disk.
_RESTORE_LOCK = threading.Lock()

CONFIG_MEMBER = "config/mycroft.conf"
CONFIG_PREFIX = "config/"
SKILLS_PREFIX = "skills/"
DATA_PREFIX = "data/"
ABOUT_MEMBER = "backup.json"
INSTALLED_MEMBER = "installed.json"
FORMAT_VERSION = 1

#: Under the user's data folder, only OpenVoiceOS' own folders (and its
#: distributions'): names starting with these, in any case.
DATA_DIRS = ("mycroft", "ovos", "openvoiceos", "emkay")

#: Folders that are fetched or made again, never in a backup.
SKIP_DIRS = frozenset({"intent_cache", "models", "model", "cache", "caches", "downloads",
                       "emkay-mobile", "__pycache__", ".ovos-webui-backups"})

#: Refuse an archive that unpacks to more than this. It guards against a
#: small archive that expands to fill the disk.
MAX_UNPACKED_BYTES = 64 * 1024 * 1024

#: Refuse an archive with more members than this.
MAX_MEMBERS = 5000

#: Refuse a single member larger than this. A ``mycroft.conf`` or a skill's
#: ``settings.json`` is a few kilobytes; a megabyte is already generous. This
#: stops one member that is under the whole-archive limit but still large
#: enough that decoding and ``json.loads`` on it would exhaust the memory of a
#: small device.
MAX_MEMBER_BYTES = 1024 * 1024


class RestoreError(ValueError):
    """Raised when an uploaded archive is refused."""


def archive_name(everything: bool = False) -> str:
    """Return the file name to offer for download."""
    kind = "everything" if everything else "settings"
    return f"ovos-backup-{kind}-{timestamp()}.tar.gz"


def data_root() -> Path:
    """The user's data folder (``$XDG_DATA_HOME``, else ``~/.local/share``)."""
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")


def _is_ovos_data_dir(name: str) -> bool:
    return name.lower().startswith(DATA_DIRS)


def _text_or_none(path: Path) -> bytes | None:
    """The bytes of a small text file, else None (a model, a database, a link)."""
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_MEMBER_BYTES:
            return None
        raw = path.read_bytes()
        raw.decode("utf-8")
        return raw
    except (OSError, UnicodeDecodeError):
        return None


def _walk_text(top: Path, skip: Path | None = None):
    """(path, path relative to ``top``) for every small text file under ``top``."""
    for dirpath, dirnames, filenames in os.walk(top):
        here = Path(dirpath)
        # hidden ones are the panel's own (its sessions, its backups) or a
        # program's state: never in a backup
        dirnames[:] = sorted(d for d in dirnames
                             if d.lower() not in SKIP_DIRS and not d.startswith(".")
                             and not (here / d).is_symlink()
                             and (skip is None or (here / d) != skip))
        for name in sorted(filenames):
            if name.startswith("."):
                continue
            path = here / name
            if _text_or_none(path) is not None:
                yield path, path.relative_to(top).as_posix()


def installed_packages() -> list[str]:
    """The skills and plugins installed here, by their package names."""
    try:
        from importlib import metadata
    except ImportError:  # pragma: no cover
        return []
    out = set()
    for dist in metadata.distributions():
        name = (dist.metadata.get("Name") or "").strip().lower().replace("_", "-")
        if name.startswith(("ovos-skill-", "skill-")) or "-plugin" in name:
            out.add(name)
    return sorted(out)


def _add_bytes(tar: tarfile.TarFile, name: str, data: bytes) -> None:
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mtime = int(time.time())
    tar.addfile(info, io.BytesIO(data))


def make_archive(everything: bool = False) -> bytes:
    """Return a gzip tar archive: the settings, or everything (see the module)."""
    buf = io.BytesIO()
    total = 0
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        _add_bytes(tar, ABOUT_MEMBER, json.dumps({
            "what": "everything" if everything else "settings",
            "version": FORMAT_VERSION, "made": int(time.time())}).encode())
        conf = user_config_path()
        if conf.is_file():
            tar.add(str(conf), arcname=CONFIG_MEMBER)
        if everything:
            # the other text files beside mycroft.conf (the skills' settings
            # have their own members below)
            if conf.parent.is_dir():
                for path, rel in _walk_text(conf.parent, skip=skills_root()):
                    if path == conf:
                        continue
                    total += path.stat().st_size
                    if total > MAX_UNPACKED_BYTES // 2:
                        break
                    tar.add(str(path), arcname=CONFIG_PREFIX + rel)
            data = data_root()
            if data.is_dir():
                for top in sorted(data.iterdir()):
                    if not top.is_dir() or top.is_symlink() or not _is_ovos_data_dir(top.name) \
                            or top.name.lower() in SKIP_DIRS:
                        continue
                    for path, rel in _walk_text(top):
                        total += path.stat().st_size
                        if total > MAX_UNPACKED_BYTES // 2:
                            break
                        tar.add(str(path), arcname=f"{DATA_PREFIX}{top.name}/{rel}")
            _add_bytes(tar, INSTALLED_MEMBER, json.dumps(installed_packages()).encode())
        root = skills_root()
        if root.is_dir():
            for child in sorted(root.iterdir()):
                if not child.is_dir() or child.name.startswith("."):
                    continue
                try:
                    validate_skill_id(child.name)
                except ValueError:
                    continue
                settings = child / "settings.json"
                if settings.is_file():
                    tar.add(str(settings), arcname=f"{SKILLS_PREFIX}{child.name}/settings.json")
    return buf.getvalue()


def _check_member(member: tarfile.TarInfo, everything: bool = False) -> None:
    """Raise when a member is not a plain file in an allowed place.

    The other files beside mycroft.conf and OpenVoiceOS' data are allowed only
    in an archive that says first (``backup.json``) that it holds everything.
    """
    name = member.name
    if member.issym() or member.islnk():
        raise RestoreError(f"the archive holds a link: {name}")
    if member.isdir():
        return
    if not member.isfile():
        raise RestoreError(f"the archive holds a special file: {name}")
    if name.startswith("/") or "\x00" in name:
        raise RestoreError(f"the archive holds an absolute path: {name}")
    parts = Path(name).parts
    if ".." in parts or any(p.endswith(":") for p in parts[:1] if ":" in p):
        raise RestoreError(f"the archive holds a parent reference: {name}")
    if name in (CONFIG_MEMBER, ABOUT_MEMBER, INSTALLED_MEMBER):
        return
    if len(parts) == 3 and parts[0] == "skills" and parts[2] == "settings.json":
        validate_skill_id(parts[1])
        return
    if any(p.startswith(".") or p.lower() in SKIP_DIRS for p in parts):
        raise RestoreError(f"the archive holds an unexpected file: {name}")
    # everything: the other files beside mycroft.conf, and OpenVoiceOS' own data
    if everything and len(parts) >= 2 and parts[0] == "config":
        return
    if everything and len(parts) >= 3 and parts[0] == "data" and _is_ovos_data_dir(parts[1]):
        return
    raise RestoreError(f"the archive holds an unexpected file: {name}")


def _iter_members(tar: tarfile.TarFile):
    """Yield members one at a time, counting as we go.

    ``getmembers()`` parses the whole archive first and keeps every header in
    memory, so a small archive with a huge number of members costs a lot of
    memory before any limit is applied. Iterating the file object reads one
    header at a time, so the count and the size limits bite immediately.
    """
    total = 0
    for count, member in enumerate(tar, start=1):
        if count > MAX_MEMBERS:
            raise RestoreError("the archive holds too many files")
        if member.isfile():
            if member.size > MAX_MEMBER_BYTES:
                raise RestoreError(f"{member.name} is too large to be a "
                                   "settings file")
            total += member.size
            if total > MAX_UNPACKED_BYTES:
                raise RestoreError("the archive unpacks to too much data")
        yield member


def _validate_text(name: str, raw: bytes) -> str:
    """The text of a member that only has to be text (a data file, a skill's own file)."""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as err:
        raise RestoreError(f"{name} is not valid UTF-8 text") from err


def _validate_payload(name: str, raw: bytes) -> str:
    """Return the text of a member, after checking it is what it claims to be.

    A restore replaces the live configuration. Writing bytes that do not decode,
    or JSON that does not parse, would leave the device with a file no service
    can read, and the page would still answer 200.
    """
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as err:
        raise RestoreError(f"{name} is not valid UTF-8 text") from err
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as err:
        raise RestoreError(f"{name} is not valid JSON: {err}") from err
    if not isinstance(parsed, dict):
        raise RestoreError(f"{name} must hold a mapping")
    return text


def _everything(info: dict[str, Any]) -> bool:
    about = info.get(ABOUT_MEMBER)
    return isinstance(about, dict) and about.get("what") == "everything"


def _read_json(name: str, raw: bytes) -> Any:
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as err:
        raise RestoreError(f"{name} is not valid JSON: {err}") from err


def _about(info: dict[str, Any]) -> dict[str, Any]:
    """What kind of backup it was, and the packages it had that this one lacks."""
    about = info.get(ABOUT_MEMBER) if isinstance(info.get(ABOUT_MEMBER), dict) else {}
    had = info.get(INSTALLED_MEMBER)
    had = sorted({str(p) for p in had if isinstance(p, str)}) if isinstance(had, list) else []
    here = set(installed_packages()) if had else set()
    return {"what": about.get("what") or "settings", "made": about.get("made"),
            "missing": [p for p in had if p not in here]}


def peek_archive(blob: bytes) -> dict[str, Any]:
    """What an archive holds, checked like a restore but writing nothing."""
    if len(blob) > MAX_UPLOAD_BYTES:
        raise RestoreError("the upload is too large")
    try:
        tar = tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz")  # noqa: SIM115 - closed below
    except tarfile.TarError as err:
        raise RestoreError(f"this is not a gzip tar archive: {err}") from err
    info: dict[str, Any] = {}
    config, skills, data, other = False, [], 0, 0
    try:
        with tar:
            for member in _iter_members(tar):
                _check_member(member, _everything(info))
                if not member.isfile():
                    continue
                name = member.name
                if name in (ABOUT_MEMBER, INSTALLED_MEMBER):
                    handle = tar.extractfile(member)
                    info[name] = _read_json(name, handle.read(MAX_MEMBER_BYTES + 1) if handle else b"")
                elif name == CONFIG_MEMBER:
                    config = True
                elif name.startswith(SKILLS_PREFIX):
                    skills.append(Path(name).parts[1])
                elif name.startswith(DATA_PREFIX):
                    data += 1
                else:
                    other += 1
    except tarfile.TarError as err:
        raise RestoreError(f"the archive could not be read: {err}") from err
    had = info.get(INSTALLED_MEMBER)
    return {**_about(info), "config": config, "skills": sorted(skills), "data_files": data,
            "config_files": other, "installed": had if isinstance(had, list) else []}


def restore_archive(blob: bytes, bus=None) -> dict[str, Any]:
    """Unpack ``blob`` over the live files, serialized so two restores never mix.

    A restore is the heaviest configuration write the panel offers, so the
    running services are told about it like any other. Told after the lock is
    released: the notify is a bounded bus call, and holding the restore lock
    across it would block a second restore on the network rather than on disk.
    """
    with _RESTORE_LOCK:
        result = _restore_archive(blob)
    # "restored" holds the paths written, not the member names. A config file
    # that already matched was not rewritten, but the running services are
    # still told: they may hold values the file no longer has, and the person
    # restoring expects the device to follow the backup.
    config = str(user_config_path())
    if config in result.get("restored", ()) or config in result.get("unchanged", ()):
        from ovos_webui import configio

        result["applied"] = configio.notify_config_changed(
            configio.read_user_config(), bus)
    return result


def _same_as_live(target: Path, text: str) -> bool:
    """True when ``target`` already holds exactly ``text``."""
    try:
        return target.read_text(encoding="utf-8") == text
    except (OSError, UnicodeDecodeError):
        return False


def _restore_archive(blob: bytes) -> dict[str, Any]:
    """Unpack ``blob`` over the live files, after checking every member.

    The work happens in three stages, so a failure never leaves the device with
    half of a restore:

    1. read and check every member, in memory;
    2. write each new file beside its target, as a temporary file;
    3. back up the live file and rename the temporary one over it.

    Only the last stage touches a live file, and by then everything has been
    read, decoded and parsed. A disk error in the middle of stage 3 is reported
    and the files that were already replaced are named in the error.
    """
    if len(blob) > MAX_UPLOAD_BYTES:
        raise RestoreError("the upload is too large")
    try:
        tar = tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz")  # noqa: SIM115 - closed below
    except tarfile.TarError as err:
        raise RestoreError(f"this is not a gzip tar archive: {err}") from err

    # ── stage 1: read and check everything ───────────────────────────────────
    staged: list[tuple[Path, str, Path]] = []
    unchanged: list[str] = []
    info: dict[str, Any] = {}
    try:
        with tar:
            for member in _iter_members(tar):
                _check_member(member, _everything(info))
                if not member.isfile():
                    continue
                handle = tar.extractfile(member)
                if handle is None:  # pragma: no cover - defensive
                    continue
                # Read against the per-member cap, not the whole-archive one:
                # the header size was already checked, but a header can lie, so
                # the read itself is bounded too.
                raw = handle.read(MAX_MEMBER_BYTES + 1)
                if len(raw) > MAX_MEMBER_BYTES:
                    raise RestoreError(f"{member.name} is too large to be a "
                                       "settings file")
                if member.name in (ABOUT_MEMBER, INSTALLED_MEMBER):
                    info[member.name] = _read_json(member.name, raw)
                    continue
                if member.name == CONFIG_MEMBER:
                    text = _validate_payload(member.name, raw)
                    target = user_config_path()
                    root = user_config_path().parent
                elif member.name.startswith(CONFIG_PREFIX):
                    text = _validate_text(member.name, raw)
                    root = user_config_path().parent
                    target = root / member.name[len(CONFIG_PREFIX):]
                elif member.name.startswith(DATA_PREFIX):
                    text = _validate_text(member.name, raw)
                    root = data_root()
                    target = root / member.name[len(DATA_PREFIX):]
                else:
                    text = _validate_payload(member.name, raw)
                    # Build the path with the same function the skill settings
                    # page uses. It validates the id and checks that the result
                    # really sits inside the skills directory, so a skill
                    # directory that is a link to somewhere else is refused
                    # here rather than followed.
                    skill_id = Path(member.name).parts[1]
                    try:
                        target = settings_path(skill_id)
                    except (UnsafeIdentifier, SkillSettingsError) as err:
                        raise RestoreError(
                            f"{member.name} cannot be restored: {err}") from err
                    root = skills_root()
                # A file that already holds exactly this text is left alone:
                # rewriting it would only push a real earlier save out of its
                # backup directory, for a change of nothing.
                if _same_as_live(target, text):
                    unchanged.append(str(target))
                    continue
                staged.append((target, text, root))
    except tarfile.TarError as err:
        raise RestoreError(f"the archive could not be read: {err}") from err

    if not staged and not unchanged:
        raise RestoreError("the archive holds nothing to restore")
    extra = _about(info)
    if not staged:
        return {"restored": [], "backups": [], "unchanged": unchanged, **extra}

    # ── stage 2: write every new file beside its target ──────────────────────
    temporaries: list[tuple[Path, Path, Path]] = []
    try:
        for target, text, root in staged:
            temporaries.append((target, stage_file(target, text, within=root), root))
    except UnsafeIdentifier as err:
        for _, tmp, _root in temporaries:
            tmp.unlink(missing_ok=True)
        raise RestoreError(str(err)) from err
    except OSError as err:
        for _, tmp, _root in temporaries:
            tmp.unlink(missing_ok=True)
        raise RestoreError(f"the restore could not be prepared: {err}") from err

    # ── stage 3: back up, then rename each one into place ────────────────────
    written: list[str] = []
    backups: list[str] = []
    try:
        for target, tmp, root in temporaries:
            backup = commit_staged(target, tmp, within=root)
            written.append(str(target))
            if backup:
                backups.append(str(backup))
    except UnsafeIdentifier as err:
        for _, tmp, _root in temporaries:
            tmp.unlink(missing_ok=True)
        raise RestoreError(str(err)) from err
    except OSError as err:
        for _, tmp, _root in temporaries:
            tmp.unlink(missing_ok=True)
        raise RestoreError(
            f"the restore stopped part way: {err}. "
            f"These files were replaced: {', '.join(written) or 'none'}. "
            f"The files they replaced are in the backup directories.") from err
    return {"restored": written, "backups": backups, "unchanged": unchanged, **extra}
