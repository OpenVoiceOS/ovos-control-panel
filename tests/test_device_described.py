"""Device as a described page (#373): volume, microphone, power and companion
plugins, answered in the panel itself."""
from ovos_bus_client.message import Message


def signed(client):
    client.headers["Authorization"] = "Bearer s3cret-token"
    return client


def answer(bus, ask, data):
    bus.on(ask, lambda m: bus.emit(m.response(data)))


def test_it_is_a_described_page_of_the_panel(client):
    page = client.get("/api/cp/controls/page").json()["page"]
    assert page["bus"] == "ovos.webui.device."
    assert client.get("/controls").status_code == 200


def test_volume_and_microphone_are_read_and_set_over_the_bus(token_client, bus):
    answer(bus, "mycroft.volume.get", {"percent": 0.4, "muted": False})
    answer(bus, "mycroft.mic.get_status", {"muted": True})
    seen = []
    for t in ("mycroft.volume.set", "mycroft.volume.mute", "mycroft.mic.unmute", "system.mycroft.service.restart"):
        bus.on(t, lambda m, t=t: seen.append((t, m.data)))
    c = signed(token_client)
    got = c.post("/api/cp/controls/query", json={"ref": "b1"}).json()
    assert got["volume"] == 40 and got["known"] and got["mic_muted"] is True
    assert c.post("/api/cp/controls/form", json={"ref": "b2.form", "values": {"volume": 70}}).status_code == 200
    assert c.post("/api/cp/controls/act", json={"ref": "b1.a0"}).status_code == 200
    assert c.post("/api/cp/controls/act", json={"ref": "b3.a1"}).status_code == 200
    assert c.post("/api/cp/controls/act", json={"ref": "b4.a0"}).status_code == 200
    kinds = [s[0] for s in seen]
    assert "mycroft.volume.set" in kinds and "mycroft.volume.mute" in kinds
    assert "mycroft.mic.unmute" in kinds and "system.mycroft.service.restart" in kinds
    assert dict(seen)["mycroft.volume.set"]["percent"] == 0.7


def test_the_companions_are_listed(token_client):
    c = signed(token_client)
    items = c.post("/api/cp/controls/query", json={"ref": "b6"}).json()["items"]
    assert items and {"id", "package", "installed", "state"} <= set(items[0])


def test_changes_need_the_token(token_client):
    assert token_client.post("/api/cp/controls/act", json={"ref": "b4.a1"}).status_code == 401
