import pytest

from npc_dialogue import db, rules, service
from npc_dialogue.brain import FakeBrain
from npc_dialogue.models import Action, Emotion, NPCReply


class ScriptedBrain:
    """Returns a fixed proposal so the game rules can be tested in isolation."""

    def __init__(self, **fields):
        base = dict(
            reply="...",
            emotion=Emotion.neutral,
            relationship_delta=0,
            action=Action.none,
            new_memory="",
            memory_importance=1,
        )
        base.update(fields)
        self.proposal = NPCReply(**base)
        self.seen = None

    def respond(self, npc, relationship, memories, history, player_message):
        self.seen = dict(relationship=relationship, memories=memories, history=history)
        return self.proposal


def test_unknown_npc_raises(conn):
    with pytest.raises(service.UnknownNPCError):
        service.talk(conn, FakeBrain(), "nobody", "p1", "hi")


def test_delta_is_clamped_to_max(conn):
    r = service.talk(conn, ScriptedBrain(relationship_delta=50), "mara", "p1", "hi")
    assert r.relationship_delta == rules.MAX_DELTA
    assert r.relationship == rules.MAX_DELTA


def test_quest_blocked_for_strangers(conn):
    r = service.talk(conn, ScriptedBrain(action=Action.give_quest), "mara", "p1", "any work?")
    assert r.action is Action.none
    assert r.action_blocked
    assert r.quest is None


def test_quest_given_once_trusted(conn):
    db.change_relationship(conn, "mara", "p1", rules.QUEST_MIN_SCORE)
    r = service.talk(conn, ScriptedBrain(action=Action.give_quest), "mara", "p1", "any work?")
    assert r.action is Action.give_quest
    assert not r.action_blocked
    assert r.quest.startswith("Bring 3 iron ingots")


def test_trade_refused_when_disliked(conn):
    db.change_relationship(conn, "tobin", "p1", -50)
    r = service.talk(conn, ScriptedBrain(action=Action.open_trade), "tobin", "p1", "sell me ale")
    assert r.action is Action.none and r.action_blocked


def test_memory_and_turns_are_saved_and_fed_back(conn):
    brain = ScriptedBrain(new_memory="  The player's name is Ulas.  ", memory_importance=4)
    r = service.talk(conn, brain, "sela", "p1", "My name is Ulas")
    assert r.remembered == "The player's name is Ulas."

    brain2 = ScriptedBrain()
    service.talk(conn, brain2, "sela", "p1", "Do you remember my name?")
    assert [m.text for m in brain2.seen["memories"]] == ["The player's name is Ulas."]
    assert [t.speaker for t in brain2.seen["history"]] == ["player", "npc"]


def test_fake_brain_full_flow(conn):
    brain = FakeBrain()
    r1 = service.talk(conn, brain, "mara", "p1", "My name is Ulas")
    assert "Ulas" in r1.reply and r1.remembered
    r2 = service.talk(conn, brain, "mara", "p1", "You are useless")
    assert r2.emotion is Emotion.angry and r2.relationship < 0


def test_fake_brain_earns_quest_through_trust(conn):
    brain = FakeBrain()
    first = service.talk(conn, brain, "mara", "p1", "Any work for me?")
    assert first.action is Action.none and "know you better" in first.reply
    while db.get_relationship(conn, "mara", "p1") < rules.QUEST_MIN_SCORE:
        service.talk(conn, brain, "mara", "p1", "Thank you")
    last = service.talk(conn, brain, "mara", "p1", "Any work for me?")
    assert last.action is Action.give_quest and last.quest
