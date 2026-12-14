"""Data shapes shared by the brain, the service and the HTTP API."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class Emotion(str, Enum):
    neutral = "neutral"
    happy = "happy"
    angry = "angry"
    sad = "sad"
    afraid = "afraid"
    suspicious = "suspicious"
    amused = "amused"


class Action(str, Enum):
    none = "none"
    give_quest = "give_quest"
    open_trade = "open_trade"
    share_rumor = "share_rumor"
    end_conversation = "end_conversation"


class NPCReply(BaseModel):
    """What the brain returns for one player line.

    The brain only *proposes*: the service clamps the relationship change and
    checks every action against the game rules before anything is applied.
    """

    reply: str
    emotion: Emotion
    relationship_delta: int
    action: Action
    new_memory: str = ""  # empty string = nothing worth remembering
    memory_importance: int = 1


# JSON schema sent to the model as a structured output format. Written by hand
# so it stays flat (no $defs) and every field is required.
REPLY_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "reply": {
            "type": "string",
            "description": "What the character says out loud, in character, 1-4 sentences.",
        },
        "emotion": {"type": "string", "enum": [e.value for e in Emotion]},
        "relationship_delta": {
            "type": "integer",
            "description": "How this line changes the character's opinion of the player, from -10 to 10.",
        },
        "action": {"type": "string", "enum": [a.value for a in Action]},
        "new_memory": {
            "type": "string",
            "description": "A short fact worth remembering about the player, or an empty string.",
        },
        "memory_importance": {
            "type": "integer",
            "description": "1 (trivial) to 5 (life-changing). Ignored when new_memory is empty.",
        },
    },
    "required": [
        "reply",
        "emotion",
        "relationship_delta",
        "action",
        "new_memory",
        "memory_importance",
    ],
    "additionalProperties": False,
}


class NPC(BaseModel):
    id: str
    name: str
    role: str
    persona: str
    greeting: str
    quest: str


class Memory(BaseModel):
    text: str
    importance: int
    created_at: float


class Turn(BaseModel):
    speaker: str  # "player" or "npc"
    text: str


class TalkRequest(BaseModel):
    player_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=1000)


class TalkResponse(BaseModel):
    npc_id: str
    reply: str
    emotion: Emotion
    action: Action
    action_blocked: bool
    relationship: int
    relationship_delta: int
    remembered: str | None
    quest: str | None
