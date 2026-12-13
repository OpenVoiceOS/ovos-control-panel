"""Tests for the backup that holds everything (#209)."""
import io
import json
import tarfile

import pytest

from ovos_webui import backupio, configio


def _names(blob):
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tar:
        return sorted(tar.getnames())


def _archive(members):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


@pytest.fixture
def ovos_data():
    """OpenVoiceOS' data, a stranger's data, and things never kept."""
    root = backupio.data_root()
    (root / "mycroft" / "learners").mkdir(parents=True, exist_ok=True)
    (root / "mycroft" / "learners" / "sofie.json").write_text('{"grade": 1}', encoding="utf-8")
    (root / "mycroft" / "intent_cache").mkdir(parents=True, exist_ok=True)
    (root / "mycroft" / "intent_cache" / "x.intent").write_text("cache", encoding="utf-8")
    (root / "ovos-teacher-core").mkdir(parents=True, exist_ok=True)
    (root / "ovos-teacher-core" / "notes.txt").write_text("hello", encoding="utf-8")
    (root / "ovos-teacher-core" / "model.bin").write_bytes(b"\xff\xfe\x00binary")
    (root / "someone-else").mkdir(parents=True, exist_ok=True)
    (root / "someone-else" / "secret.txt").write_text("not ours", encoding="utf-8")
    yield root


def test_settings_is_as_before(client, make_skill, ovos_data):
    make_skill("skill-a", {"volume": 3})
    names = _names(client.get("/api/backup").content)
    assert not any(n.startswith("data/") for n in names)
    assert "installed.json" not in names


def test_everything_holds_ovos_data_only(client, make_skill, ovos_data):
    client.put("/api/config", json={"text": '{"lang": "da-dk"}', "format": "json"})
    make_skill("skill-a", {"volume": 3})
    r = client.get("/api/backup?what=everything")
    assert r.status_code == 200
    assert "everything" in r.headers["content-disposition"]
    names = _names(r.content)
    assert "data/mycroft/learners/sofie.json" in names
    assert "data/ovos-teacher-core/notes.txt" in names
    assert "installed.json" in names and "backup.json" in names
    assert not any("intent_cache" in n for n in names), "a cache is made again"
    assert not any(n.endswith("model.bin") for n in names), "binary files are fetched again"
    assert not any("someone-else" in n for n in names), "only OpenVoiceOS' own folders"
    assert not any("/." in n for n in names), "never a hidden file (the panel's sessions)"


def test_everything_restores_what_it_saved(client, make_skill, ovos_data):
    """A file it made is one it takes back, with the panel's hidden files beside mycroft.conf."""
    conf = configio.user_config_path()
    conf.parent.mkdir(parents=True, exist_ok=True)
    (conf.parent / ".ovos-webui-sessions.json").write_text("{}", encoding="utf-8")
    blob = client.get("/api/backup?what=everything").content
    peek = client.post("/api/restore/peek", files={"file": ("b.tar.gz", blob, "application/gzip")})
    assert peek.status_code == 200, peek.text


def test_everything_round_trip(client, make_skill, ovos_data):
    make_skill("skill-a", {"volume": 3})
    blob = client.get("/api/backup?what=everything").content
    (ovos_data / "mycroft" / "learners" / "sofie.json").write_text('{"grade": 5}', encoding="utf-8")
    peek = client.post("/api/restore/peek", files={"file": ("b.tar.gz", blob, "application/gzip")}).json()
    assert peek["what"] == "everything" and peek["data_files"] >= 2 and "skill-a" in peek["skills"]
    r = client.post("/api/restore", files={"file": ("b.tar.gz", blob, "application/gzip")})
    assert r.status_code == 200, r.text
    assert r.json()["what"] == "everything"
    assert json.loads((ovos_data / "mycroft" / "learners" / "sofie.json").read_text()) == {"grade": 1}


def test_missing_packages_are_named(client):
    about = json.dumps({"what": "everything", "version": 1}).encode()
    blob = _archive({"backup.json": about, "installed.json": b'["ovos-skill-not-here-at-all"]',
                     "config/mycroft.conf": b'{"lang": "en-us"}'})
    r = client.post("/api/restore", files={"file": ("b.tar.gz", blob, "application/gzip")})
    assert r.status_code == 200, r.text
    assert r.json()["missing"] == ["ovos-skill-not-here-at-all"]


@pytest.mark.parametrize("name", ["data/someone-else/x.txt", "data/mycroft/intent_cache/x",
                                  "data/mycroft/../../x", "config/.hidden/x"])
def test_everything_still_refuses(client, name):
    about = json.dumps({"what": "everything", "version": 1}).encode()
    blob = _archive({"backup.json": about, name: b"x"})
    r = client.post("/api/restore", files={"file": ("b.tar.gz", blob, "application/gzip")})
    assert r.status_code == 400, f"{name} was accepted"


def test_data_needs_everything_first(client):
    blob = _archive({"data/mycroft/x.json": b"{}"})
    r = client.post("/api/restore", files={"file": ("b.tar.gz", blob, "application/gzip")})
    assert r.status_code == 400
    assert configio.read_user_config() is not None
