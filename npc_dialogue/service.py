"""One conversation turn: recall, ask the brain, then apply the game rules."""

from __future__ import annotations

import sqlite3

from . import db, rules
from .brain import Brain
from .models import Action, TalkResponse


class UnknownNPCError(KeyError):
    pass


def talk(
    conn: sqlite3.Connection, brain: Brain, npc_id: str, player_id: str, message: str
) -> TalkResponse:
    npc = db.get_npc(conn, npc_id)
    if npc is None:
        raise UnknownNPCError(npc_id)

    score = db.get_relationship(conn, npc_id, player_id)
    memories = db.recall(conn, npc_id, player_id, cue=message)
    history = db.recent_turns(conn, npc_id, player_id)

    proposal = brain.respond(npc, score, memories, history, message)

    # The model proposes; the game rules decide.
    delta = rules.clamp_delta(proposal.relationship_delta)
    new_score = db.change_relationship(conn, npc_id, player_id, delta)
    allowed = rules.action_allowed(proposal.action, new_score)
    action = proposal.action if allowed else Action.none

    db.add_turn(conn, npc_id, player_id, "player", message)
    db.add_turn(conn, npc_id, player_id, "npc", proposal.reply)
    remembered = None
    if proposal.new_memory and proposal.new_memory.strip():
        remembered = proposal.new_memory.strip()
        db.add_memory(conn, npc_id, player_id, remembered, proposal.memory_importance)

    return TalkResponse(
        npc_id=npc_id,
        reply=proposal.reply,
        emotion=proposal.emotion,
        action=action,
        action_blocked=not allowed,
        relationship=new_score,
        relationship_delta=delta,
        remembered=remembered,
        quest=npc.quest if action is Action.give_quest else None,
    )
