"""Game rules. The brain is told about them, and the service enforces them."""

from __future__ import annotations

from .models import Action

MAX_DELTA = 10          # the brain may not move the score more than this per line
QUEST_MIN_SCORE = 20    # a character only hands out its quest to someone it likes
TRADE_MIN_SCORE = -20   # and refuses to trade with someone it dislikes


def action_allowed(action: Action, score: int) -> bool:
    if action is Action.give_quest:
        return score >= QUEST_MIN_SCORE
    if action is Action.open_trade:
        return score >= TRADE_MIN_SCORE
    return True


def clamp_delta(delta: int) -> int:
    return max(-MAX_DELTA, min(MAX_DELTA, delta))
