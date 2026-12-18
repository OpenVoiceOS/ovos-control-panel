"""The Voice and language page's answers (``ovos.webui.voice.…``), in the panel
itself (described.answer_here): the wake word, the voice, the language and the
location, as the page has always set them – voicecfg checks and writes each
value to the user's own layer of mycroft.conf. Speech to text, how it tells
speech from silence, the pipeline and the transformers stay on All voice
settings.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ovos_webui import configio, voicecfg

#: The fields this page sets, and the one form of each.
FIELDS = ("wake_word", "tts_module", "tts_fallback", "lang", "secondary_langs")


def _options(values: list[str], none: bool = False) -> list[dict[str, str]]:
    out = [{"value": v, "label": v} for v in values]
    return ([{"value": "", "label": "—"}] if none else []) + out


def get(_data: dict, _r=None) -> dict[str, Any]:
    s = voicecfg.get_settings()["fields"]

    def now(name: str) -> Any:
        f = s.get(name) or {}
        return f.get("value") if f.get("value") not in (None, "") else f.get("effective")

    wake = now("wake_word") or ""
    tts = now("tts_module") or ""
    second = now("secondary_langs") or []
    return {
        "wake_word": wake, "wake_words": _options(sorted({*(s["wake_word"].get("options") or []), *([wake] if wake else [])})),
        "tts_module": tts, "tts_modules": _options(sorted({*(s["tts_module"].get("options") or []), *([tts] if tts else [])})),
        "tts_fallback": now("tts_fallback") or "", "tts_fallbacks": _options(s["tts_fallback"].get("options") or [], none=True),
        "lang": now("lang") or "", "secondary_langs": ", ".join(second) if isinstance(second, list) else "",
        "path": str(configio.user_config_path()),
    }


def put(data: dict, r=None) -> dict[str, Any]:
    bus = r.bus() if r is not None else None
    for name in FIELDS:
        if name not in data:
            continue
        value = data[name]
        if name == "secondary_langs":
            value = [x.strip() for x in str(value or "").split(",") if x.strip()]
        try:
            voicecfg.set_value(name, value, bus=bus)
        except voicecfg.VoiceConfigError as err:
            raise ValueError(str(err)) from None
    return get({}, r)


def _sample() -> str:
    """"Hello, this is how I sound." in the device's own language, from the panel's words."""
    lang = str(configio.read_merged_config().get("lang") or "en").lower().split("-")[0]
    here = Path(__file__).resolve().parent / "i18n"
    for code in (lang, "en"):
        try:
            words = json.loads((here / f"{code}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if words.get("voice.tts.sample"):
            return str(words["voice.tts.sample"])
    return "Hello, this is how I sound."


def hear(_data: dict, r=None) -> dict[str, Any]:
    """A sample in the voice in use now, spoken on the device."""
    from ovos_bus_client.message import Message
    r.need_bus().emit(Message("speak", {"utterance": _sample()}))
    return {}


def locate(_data: dict, r=None) -> dict[str, Any]:
    from ovos_webui import system
    return system.detect_location(r.need_bus())


ANSWERS = {
    "ovos.webui.voice.get": get,
    "ovos.webui.voice.set": put,
    "ovos.webui.voice.hear": hear,
    "ovos.webui.voice.locate": locate,
}
