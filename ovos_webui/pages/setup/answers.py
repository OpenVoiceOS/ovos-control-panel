"""The Setup guide's own steps, described (``ovos.webui.setup.…``) so a
device's own screen can walk through them (#373); answered in the panel
itself. The browser's Setup page stays as it was: it puts these steps and a
distribution's own (webui.setup) together itself.
"""
from __future__ import annotations

import time
from typing import Any

#: The languages the guide offers, as the browser's Setup page does
LANGS = (("en-us", "English (US)"), ("en-gb", "English (UK)"), ("es-es", "Español"), ("pt-pt", "Português"),
         ("pt-br", "Português (Brasil)"), ("fr-fr", "Français"), ("de-de", "Deutsch"), ("it-it", "Italiano"),
         ("nl-nl", "Nederlands"), ("ca-es", "Català"), ("gl-es", "Galego"), ("eu-es", "Euskara"),
         ("ar-sa", "العربية"), ("ru-ru", "Русский"), ("uk-ua", "Українська"), ("pl-pl", "Polski"),
         ("sv-se", "Svenska"), ("da-dk", "Dansk"), ("fi-fi", "Suomi"), ("cs-cz", "Čeština"),
         ("tr-tr", "Türkçe"), ("zh-cn", "中文"), ("ja-jp", "日本語"), ("ko-kr", "한국어"), ("hi-in", "हिन्दी"))


def get(_data: dict, r=None) -> dict[str, Any]:
    """Whether a code is set, and the language with the ones to choose from."""
    from ovos_webui import configio
    merged = configio.read_merged_config()
    lang = str(merged.get("lang") or "en-us").lower()
    langs = [{"value": v, "label": label} for v, label in LANGS]
    if not any(x["value"] == lang for x in langs):
        langs.insert(0, {"value": lang, "label": lang})
    has_token = bool(((merged.get("webui") or {}).get("access_token") or "").strip())
    return {"lang": lang, "langs": langs, "has_token": has_token, "no_token": not has_token}


def language(data: dict, r=None) -> dict[str, Any]:
    """Save the language, as the browser's Setup page does (the quick form)."""
    from ovos_webui import configio
    lang = str(data.get("lang") or "").strip().lower()
    if not lang or len(lang) > 20:
        raise ValueError("choose a language")
    configio.apply_quick_form({"lang": lang}, bus=r.bus() if r else None)
    return get({}, r)


def speak(data: dict, r=None) -> dict[str, Any]:
    """Speak a sentence out loud: does the voice work?"""
    from ovos_webui import configio, tryit
    text = str(data.get("text") or "").strip()[:500]
    if not text:
        raise ValueError("write something to say")
    lang = configio.read_merged_config().get("lang") or "en-us"
    tryit.preview(r.need_bus(), text, lang)
    return {}


def wake(_data: dict, r=None) -> dict[str, Any]:
    """When the wake word was last heard (the device's activity feed): the
    page asks every few seconds, so saying it shows here."""
    from ovos_webui.events import LOG_SINGLETON
    heard = [e for e in LOG_SINGLETON.since(0)["events"] if e["event"] == "wakeword"]
    if not heard:
        return {"heard": False, "not_heard": True}
    last = heard[-1]
    return {"heard": True, "not_heard": False, "at": last["time"], "word": last.get("detail") or "",
            "recent": time.time() - last["time"] < 120}


def recommended(data: dict, r=None) -> dict[str, Any]:
    from ovos_webui.pages.plugins import answers
    return answers.recommended(data, r)


def install(data: dict, r=None) -> dict[str, Any]:
    from ovos_webui.pages.plugins import answers
    return answers.install(data, r)


def job(data: dict, r=None) -> dict[str, Any]:
    from ovos_webui.pages.plugins import answers
    return answers.job(data, r)


ANSWERS = {
    "ovos.webui.setup.get": get,
    "ovos.webui.setup.language": language,
    "ovos.webui.setup.speak": speak,
    "ovos.webui.setup.wake": wake,
    "ovos.webui.setup.recommended": recommended,
    "ovos.webui.setup.install": install,
    "ovos.webui.setup.job": job,
}
