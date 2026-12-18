"""The Backup page described in controlpanel.json (#373): its messages are
answered in the panel itself, so any screen that draws a skill's page draws it."""
import base64
import io
import tarfile

import pytest

from ovos_webui import configio, described
from ovos_webui.pages.backup import answers


@pytest.fixture
def signed(token_client):
    token_client.headers["Authorization"] = "Bearer s3cret-token"
    return token_client


@pytest.fixture(autouse=True)
def _nothing_waiting():
    answers.drop({})
    yield
    answers.drop({})


def test_it_is_a_described_page_of_the_panel(client):
    page = client.get("/api/cp/backup/page").json()["page"]
    assert page["bus"] == "ovos.webui.backup."
    kinds = [b["type"] for b in page["blocks"]]
    assert kinds == ["text", "actions", "text", "upload", "status", "status", "list"]
    settings, everything = page["blocks"][1]["actions"]
    assert settings["lock"] == "optional" and everything["lock"] == "required"
    upload = page["blocks"][3]
    assert upload["unlock"] is True and ".ovosbackup" in upload["accept"]


def test_only_the_panel_uses_its_own_prefix():
    data = {"controlpanel": 1, "id": "x", "bus": "ovos.webui.backup.", "blocks": [{"type": "text", "text": "a.b"}]}
    with pytest.raises(described.DescribedError):
        described.check(data, "some-skill")
    assert described.check(data, "ovos-control-panel", own=True)[0]["bus"] == "ovos.webui.backup."
    with pytest.raises(ValueError):
        described.answer_here({"ovos.jamband.x": lambda d, r: {}})


def test_a_lock_and_an_unlock_are_checked():
    def page(action=None, upload=None):
        blocks = []
        if action:
            blocks.append({"type": "actions", "actions": [action]})
        if upload:
            blocks.append(upload)
        return {"controlpanel": 1, "id": "x", "bus": "ovos.x.", "blocks": blocks}
    dl = {"label": "a.b", "download": "ovos.x.get", "file": {"type": "text/plain"}}
    assert described.check(page({**dl, "lock": "optional"}), "p")[0]["blocks"][0]["actions"][0]["lock"] == "optional"
    with pytest.raises(described.DescribedError):
        described.check(page({**dl, "lock": "always"}), "p")
    up = {"type": "upload", "send": "ovos.x.up", "accept": [".txt"]}
    assert described.check(page(upload={**up, "unlock": True}), "p")[0]["blocks"][0]["accept"] == [".ovosbackup", ".txt"]
    with pytest.raises(described.DescribedError):
        described.check(page(upload={**up, "unlock": "yes"}), "p")


def test_download_restore_in_two_steps_and_history(signed, make_skill):
    client = signed
    client.put("/api/config", json={"text": '{"lang": "pt-pt"}', "format": "json"})
    make_skill("skill-a", {"volume": 3})
    r = client.get("/api/cp/backup/download-locked", params={"ref": "b1.a0"})
    assert r.status_code == 200 and r.headers["content-type"] == "application/gzip"
    assert "ovos-backup-settings" in r.headers["content-disposition"]
    blob = r.content
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tar:
        assert "config/mycroft.conf" in tar.getnames()

    client.put("/api/config", json={"text": '{"lang": "en-us"}', "format": "json"})
    # nothing is restored by the upload: it is read and shown
    r = client.post("/api/cp/backup/upload", data={"ref": "b3.upload"},
                    files={"file": ("b.tar.gz", blob, "application/gzip")})
    assert r.status_code == 200, r.text
    assert configio.read_user_config()["lang"] == "en-us"
    seen = client.post("/api/cp/backup/query", json={"ref": "b4"}).json()
    assert seen["pending"] is True and seen["what"] == "settings" and seen["skills"] == 1 and seen["config"]

    assert client.post("/api/cp/backup/act", json={"ref": "b4.a0"}).status_code == 200
    assert configio.read_user_config()["lang"] == "pt-pt"
    after = client.post("/api/cp/backup/query", json={"ref": "b5"}).json()
    assert after["pending"] is False and after["done"] is True and after["restored"] >= 1
    # once restored, the file is gone: a second restore says so
    assert client.post("/api/cp/backup/act", json={"ref": "b4.a0"}).status_code == 400

    items = client.post("/api/cp/backup/query", json={"ref": "b6"}).json()["items"]
    assert items and {"id", "file", "target", "when"} <= set(items[0])
    mine = next(i for i in items if i["file"] == "mycroft.conf")
    assert client.post("/api/cp/backup/act", json={"ref": "b6.a0", "key": mine["id"]}).status_code == 200


def test_a_bad_file_is_refused_and_nothing_waits(signed):
    client = signed
    r = client.post("/api/cp/backup/upload", data={"ref": "b3.upload"},
                    files={"file": ("b.tar.gz", b"not a tar", "application/gzip")})
    assert r.status_code == 400
    assert client.post("/api/cp/backup/query", json={"ref": "b4"}).json()["pending"] is False


def test_downloads_and_a_restore_need_the_token(token_client):
    assert token_client.get("/api/cp/backup/download-locked", params={"ref": "b1.a1"}).status_code == 401
    assert token_client.get("/api/cp/backup/download", params={"ref": "b1.a0"}).status_code == 401
    assert token_client.post("/api/cp/backup/act", json={"ref": "b4.a0"}).status_code == 401
