"""A page may offer packages that go well with its own ("packages"); the panel installs them."""
import pytest
from fastapi.testclient import TestClient
from ovos_utils.fakebus import FakeBus

from ovos_webui import described, installer, pages
from ovos_webui.service import create_app

from tests.test_schema import errors

PAGE = {"controlpanel": 1, "id": "tuner", "title": "tuner.title", "bus": "ovos.tuner.",
        "blocks": [{"type": "text", "text": "tuner.intro"},
                   {"type": "packages", "heading": "tuner.more", "query": "ovos.tuner.offers",
                    "packages": ["ovos-radio-provider-dr", "ovos-radio-provider-kexp"], "label": "tuner.get"},
                   {"type": "packages", "query": "ovos.tuner.offers.skill", "packages": ["ovos-skill-radio"]}]}


def test_it_is_a_list_with_the_job_under_it():
    page, refs = described.check(PAGE, "ovos-media-provider-tuner")
    assert [b["type"] for b in page["blocks"]] == ["text", "list", "job", "list"]
    offers = page["blocks"][1]
    assert offers["hide_empty"] and offers["key"] == "package" and offers["heading"] == {"key": "tuner.more"}
    assert offers["actions"][0]["install"] and offers["actions"][0]["privileged"]
    assert page["blocks"][3]["actions"][0]["label"]["key"] == "common.install"
    assert refs["job"]["block"]["packages"] == ["ovos-radio-provider-dr", "ovos-radio-provider-kexp", "ovos-skill-radio"]
    assert errors(PAGE) == []


@pytest.mark.parametrize("bad", [None, [], "ovos-skill-radio", ["ovos skill"], ["-x"], ["git+https://x"], [3], ["a" * 101]])
def test_packages_are_names(bad):
    page = {**PAGE, "blocks": [{"type": "packages", "query": "ovos.tuner.offers", "packages": bad}]}
    with pytest.raises(described.DescribedError):
        described.check(page, "ovos-media-provider-tuner")
    assert errors(page)


@pytest.fixture
def panel(monkeypatch):
    checked, refs = described.check(PAGE, "ovos-media-provider-tuner")
    answers = {"ovos.tuner.offers": {"items": [{"package": "ovos-radio-provider-dr", "name": "DR"}, {"package": "evil"}, "x"]}}
    real = described._ask
    monkeypatch.setattr(described, "_ask", lambda r, msg, data: answers.get(msg) or real(r, msg, data))
    started = []

    class Fake(installer.Installer):
        def install(self, package, check_pypi=True, bus=None):
            if package == "ovos-radio-provider-kexp":
                raise installer.InstallerBusy("another job is still running")
            job = installer.Job("install", installer.validate_package_name(package))
            self._remember(job)
            self._current = job
            started.append(package)
            return job

    monkeypatch.setattr(installer, "INSTALLER", Fake())
    page = type("P", (), {"id": "tuner", "refs": refs, "described": checked, "strings": {}})()
    from fastapi import APIRouter, FastAPI
    app, api = FastAPI(), APIRouter()
    routes = type("R", (), {"api": api, "privileged": api, "config": None, "bus": staticmethod(lambda: object()),
                            "need_bus": staticmethod(lambda: object())})()
    pages.load()                                 # the panel's own answers, the job's among them
    described.mount_shared(routes, lambda pid: page)
    app.include_router(api)
    with TestClient(app) as client:
        yield client, started


def post(client, path, **body):
    return client.post("/cp/tuner" + path, json=body)


def test_only_what_the_file_names_is_shown(panel):
    client, _ = panel
    assert post(client, "/query", ref="b1").json() == {"items": [{"package": "ovos-radio-provider-dr", "name": "DR"}]}


def test_the_panel_installs_it_and_says_how_it_goes(panel):
    client, started = panel
    assert post(client, "/query", ref="job").json() == {"state": "idle"}
    said = post(client, "/act-install", ref="b1.a0", key="ovos-radio-provider-dr").json()
    assert said["state"] == "running" and started == ["ovos-radio-provider-dr"]
    assert post(client, "/query", ref="job").json()["package"] == "ovos-radio-provider-dr"


def test_a_package_of_another_page_is_not_told_of(panel):
    client, _ = panel
    installer.INSTALLER.install("ovos-skill-days-in-history")
    assert post(client, "/query", ref="job").json() == {"state": "idle"}


@pytest.mark.parametrize("path, body, status", [
    ("/act-install", {"ref": "b1.a0", "key": "ovos-skill-radio"}, 400),         # another block's
    ("/act-install", {"ref": "b1.a0", "key": "evil"}, 400),
    ("/act-install", {"ref": "b1.a0"}, 400),
    ("/act-install", {"ref": "b1.a0", "key": "ovos-radio-provider-kexp"}, 409),  # one is running
    ("/act", {"ref": "b1.a0", "key": "ovos-radio-provider-dr"}, 400),            # has an address of its own
    ("/act-open", {"ref": "b1.a0", "key": "ovos-radio-provider-dr"}, 403),
])
def test_nothing_else_is_installed(panel, path, body, status):
    client, started = panel
    assert post(client, path, **body).status_code == status and not started


def test_installing_needs_the_token():
    app = create_app(bus=FakeBus(), host="0.0.0.0", token="s3cret-token", connect_bus=False)
    with TestClient(app, base_url="http://127.0.0.1:8500", headers={"sec-fetch-site": "same-origin"}) as c:
        assert c.post("/api/cp/plugins/act-install", json={"ref": "b1.a0"}).status_code in (401, 403)
        c.headers["Authorization"] = "Bearer s3cret-token"
        assert c.post("/api/cp/plugins/act-install", json={"ref": "b1.a0"}).status_code == 400    # no such button there
