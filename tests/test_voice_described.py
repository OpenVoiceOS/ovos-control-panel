"""Voice and language as a described page (#373): the wake word, the voice,
the language and the location, answered in the panel itself."""
from ovos_webui import configio


def signed(client):
    client.headers["Authorization"] = "Bearer s3cret-token"
    return client


def test_it_is_a_described_page_of_the_panel(client):
    page = client.get("/api/cp/voice/page").json()["page"]
    assert page["bus"] == "ovos.webui.voice."
    assert [b["type"] for b in page["blocks"]].count("form") == 3
    # All voice settings is the panel's own page, as before
    assert client.get("/voice-all").status_code in (200, 303, 307)


def test_the_language_is_read_and_saved_in_the_users_layer(token_client, bus):
    c = signed(token_client)
    assert c.get("/api/cp/voice/form", params={"ref": "b7.form"}).status_code == 200
    r = c.post("/api/cp/voice/form", json={"ref": "b7.form", "values": {"lang": "da-dk", "secondary_langs": "en-us, de-de"}})
    assert r.status_code == 200, r.text
    user = configio.read_user_config()
    assert user["lang"] == "da-dk" and user["secondary_langs"] == ["en-us", "de-de"]
    bad = c.post("/api/cp/voice/form", json={"ref": "b7.form", "values": {"lang": "not a language!"}})
    assert bad.status_code == 400


def test_hear_speaks_a_sample_on_the_device(token_client, bus):
    heard = []
    bus.on("speak", lambda m: heard.append(m.data["utterance"]))
    c = signed(token_client)
    assert c.post("/api/cp/voice/act", json={"ref": "b5.a0"}).status_code == 200
    assert heard and heard[0]
