import pytest
from fastapi.testclient import TestClient

from npc_dialogue import db
from npc_dialogue.api import create_app
from npc_dialogue.brain import FakeBrain


@pytest.fixture
def client():
    app = create_app(conn=db.connect(":memory:"), brain=FakeBrain())
    return TestClient(app)


def test_health_reports_brain(client):
    assert client.get("/health").json() == {"status": "ok", "brain": "FakeBrain"}


def test_list_and_get_npcs(client):
    assert len(client.get("/npcs").json()) == 3
    assert client.get("/npcs/tobin").json()["role"] == "innkeeper"
    assert client.get("/npcs/ghost").status_code == 404


def test_talk_and_memories(client):
    r = client.post("/npcs/sela/talk", json={"player_id": "p1", "message": "My name is Ulas"})
    assert r.status_code == 200
    body = r.json()
    assert body["remembered"] == "The player's name is Ulas."
    mem = client.get("/npcs/sela/memories", params={"player_id": "p1"}).json()
    assert mem[0]["text"] == "The player's name is Ulas."


def test_talk_validates_input(client):
    assert client.post("/npcs/sela/talk", json={"player_id": "p1", "message": ""}).status_code == 422
    assert client.post("/npcs/ghost/talk", json={"player_id": "p1", "message": "hi"}).status_code == 404
