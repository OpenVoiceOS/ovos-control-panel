"""The backup page's answers: its messages (``ovos.webui.backup.…``), answered
in the panel itself (:func:`ovos_webui.described.answer_here`), never over the
bus. The page is described in ``controlpanel.json``, so a screen that draws a
skill's page (ovos-gui-web on a device) draws this one too.

A restore is two steps: the upload is read and checked (:func:`peek`) and kept
here a while, the page shows what it holds, and only "Restore this file"
writes (:func:`restore`). A passphrase never comes here: a locked file is
opened in the browser before it is sent, and a download is locked there.
"""
from __future__ import annotations

import base64
import threading
import time
from pathlib import Path
from typing import Any

from ovos_webui import backupio

#: How long an uploaded file waits for "Restore this file".
KEEP_S = 30 * 60
MAX_HISTORY = 20

_lock = threading.Lock()
#: The file read last, and what came of the last restore.
_pending: dict[str, Any] = {}
_done: dict[str, Any] = {}


def _file(everything: bool) -> dict[str, Any]:
    blob = backupio.make_archive(everything=everything)
    return {"file": base64.b64encode(blob).decode("ascii"), "name": backupio.archive_name(everything)}


def settings(_data: dict, _r=None) -> dict[str, Any]:
    return _file(False)


def everything(_data: dict, _r=None) -> dict[str, Any]:
    return _file(True)


def peek(data: dict, _r=None) -> dict[str, Any]:
    blob = data.get("file")
    if not isinstance(blob, (bytes, bytearray)) or not blob:
        raise ValueError("no file was sent")
    try:
        seen = backupio.peek_archive(bytes(blob))
    except backupio.RestoreError as err:
        raise ValueError(str(err)) from None
    with _lock:
        _pending.clear()
        _pending.update(blob=bytes(blob), seen=seen, name=str(data.get("name") or "")[:150], at=time.time())
        _done.clear()
    return {}


def _waiting() -> dict[str, Any] | None:
    if _pending and time.time() - _pending["at"] > KEEP_S:
        _pending.clear()
    return _pending or None


def pending(_data: dict, _r=None) -> dict[str, Any]:
    with _lock:
        p = _waiting()
        if p is None:
            return {"pending": False, "done": bool(_done), **_done}
        seen = p["seen"]
        return {"pending": True, "done": False, "name": p["name"], "what": seen.get("what") or "settings",
                "made": seen.get("made"), "config": bool(seen.get("config")),
                "skills": len(seen.get("skills") or []), "config_files": seen.get("config_files") or 0,
                "data_files": seen.get("data_files") or 0, "missing": list(seen.get("missing") or [])}


def restore(_data: dict, r=None) -> dict[str, Any]:
    with _lock:
        p = _waiting()
        if p is None:
            raise ValueError("the file is no longer here; choose it again")
        blob = p["blob"]
        _pending.clear()
    try:
        result = backupio.restore_archive(blob, r.bus() if r is not None else None)
    except backupio.RestoreError as err:
        raise ValueError(str(err)) from None
    with _lock:
        _done.clear()
        _done.update(restored=len(result.get("restored") or []), unchanged=len(result.get("unchanged") or []),
                     missing=list(result.get("missing") or []), not_live=result.get("applied") is False)
    return {}


def drop(_data: dict, _r=None) -> dict[str, Any]:
    with _lock:
        _pending.clear()
        _done.clear()
    return {}


def history(_data: dict, _r=None) -> dict[str, Any]:
    from ovos_webui import history as hist
    items = []
    for b in hist.list_backups()[:MAX_HISTORY]:
        items.append({"id": b["id"], "file": b.get("file") or Path(b["id"]).name,
                      "target": b.get("target") or "", "when": int((b.get("mtime") or 0) / 1e9)})
    return {"items": items}


def revert(data: dict, r=None) -> dict[str, Any]:
    from ovos_webui import history as hist
    from ovos_webui.fsutils import UnsafeIdentifier
    try:
        hist.revert(str(data.get("id") or ""), bus=r.bus() if r is not None else None)
    except UnsafeIdentifier as err:
        raise ValueError(str(err)) from None
    return {}


ANSWERS = {
    "ovos.webui.backup.settings": settings,
    "ovos.webui.backup.everything": everything,
    "ovos.webui.backup.peek": peek,
    "ovos.webui.backup.pending": pending,
    "ovos.webui.backup.restore": restore,
    "ovos.webui.backup.drop": drop,
    "ovos.webui.backup.history": history,
    "ovos.webui.backup.revert": revert,
}
