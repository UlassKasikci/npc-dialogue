"""SQLite storage: characters, relationships, long-term memories and turns."""

from __future__ import annotations

import json
import re
import sqlite3
import time
from pathlib import Path

from .models import NPC, Memory, Turn

SCHEMA = """
CREATE TABLE IF NOT EXISTS npcs (
    id        TEXT PRIMARY KEY,
    name      TEXT NOT NULL,
    role      TEXT NOT NULL,
    persona   TEXT NOT NULL,
    greeting  TEXT NOT NULL,
    quest     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS relationships (
    npc_id    TEXT NOT NULL REFERENCES npcs(id),
    player_id TEXT NOT NULL,
    score     INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (npc_id, player_id)
);
CREATE TABLE IF NOT EXISTS memories (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    npc_id     TEXT NOT NULL REFERENCES npcs(id),
    player_id  TEXT NOT NULL,
    text       TEXT NOT NULL,
    importance INTEGER NOT NULL,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_memories_pair ON memories(npc_id, player_id);
CREATE TABLE IF NOT EXISTS turns (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    npc_id     TEXT NOT NULL REFERENCES npcs(id),
    player_id  TEXT NOT NULL,
    speaker    TEXT NOT NULL CHECK (speaker IN ('player', 'npc')),
    text       TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_turns_pair ON turns(npc_id, player_id, id);
"""

REL_MIN, REL_MAX = -100, 100
_WORD = re.compile(r"[a-zçğıöşü0-9']+", re.IGNORECASE)


def connect(path: str | Path = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


def seed(conn: sqlite3.Connection, seed_file: str | Path) -> int:
    npcs = json.loads(Path(seed_file).read_text(encoding="utf-8"))
    with conn:
        for n in npcs:
            conn.execute(
                "INSERT OR REPLACE INTO npcs (id, name, role, persona, greeting, quest)"
                " VALUES (:id, :name, :role, :persona, :greeting, :quest)",
                n,
            )
    return len(npcs)


def list_npcs(conn: sqlite3.Connection) -> list[NPC]:
    rows = conn.execute("SELECT * FROM npcs ORDER BY name").fetchall()
    return [NPC(**dict(r)) for r in rows]


def get_npc(conn: sqlite3.Connection, npc_id: str) -> NPC | None:
    row = conn.execute("SELECT * FROM npcs WHERE id = ?", (npc_id,)).fetchone()
    return NPC(**dict(row)) if row else None


def get_relationship(conn: sqlite3.Connection, npc_id: str, player_id: str) -> int:
    row = conn.execute(
        "SELECT score FROM relationships WHERE npc_id = ? AND player_id = ?",
        (npc_id, player_id),
    ).fetchone()
    return row["score"] if row else 0


def change_relationship(
    conn: sqlite3.Connection, npc_id: str, player_id: str, delta: int
) -> int:
    """Add delta, clamped to [-100, 100], and return the new score."""
    new = max(REL_MIN, min(REL_MAX, get_relationship(conn, npc_id, player_id) + delta))
    with conn:
        conn.execute(
            "INSERT INTO relationships (npc_id, player_id, score) VALUES (?, ?, ?)"
            " ON CONFLICT(npc_id, player_id) DO UPDATE SET score = excluded.score",
            (npc_id, player_id, new),
        )
    return new


def add_memory(
    conn: sqlite3.Connection, npc_id: str, player_id: str, text: str, importance: int
) -> None:
    importance = max(1, min(5, importance))
    with conn:
        conn.execute(
            "INSERT INTO memories (npc_id, player_id, text, importance, created_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (npc_id, player_id, text.strip(), importance, time.time()),
        )


def recall(
    conn: sqlite3.Connection, npc_id: str, player_id: str, cue: str, k: int = 5
) -> list[Memory]:
    """Pick the k memories most worth bringing up for this player line.

    Score = importance + keyword overlap with the cue + a small recency bonus,
    so a vital old fact still beats yesterday's small talk.
    """
    rows = conn.execute(
        "SELECT text, importance, created_at FROM memories"
        " WHERE npc_id = ? AND player_id = ? ORDER BY created_at",
        (npc_id, player_id),
    ).fetchall()
    if not rows:
        return []
    cue_words = {w.lower() for w in _WORD.findall(cue) if len(w) > 2}
    newest = rows[-1]["created_at"]
    oldest = rows[0]["created_at"]
    span = max(newest - oldest, 1e-9)

    def score(r: sqlite3.Row) -> float:
        words = {w.lower() for w in _WORD.findall(r["text"])}
        overlap = len(cue_words & words)
        recency = (r["created_at"] - oldest) / span  # 0 (oldest) .. 1 (newest)
        return r["importance"] + 2.0 * overlap + recency

    best = sorted(rows, key=score, reverse=True)[:k]
    return [Memory(**dict(r)) for r in best]


def add_turn(
    conn: sqlite3.Connection, npc_id: str, player_id: str, speaker: str, text: str
) -> None:
    with conn:
        conn.execute(
            "INSERT INTO turns (npc_id, player_id, speaker, text, created_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (npc_id, player_id, speaker, text, time.time()),
        )


def recent_turns(
    conn: sqlite3.Connection, npc_id: str, player_id: str, n: int = 8
) -> list[Turn]:
    rows = conn.execute(
        "SELECT speaker, text FROM turns WHERE npc_id = ? AND player_id = ?"
        " ORDER BY id DESC LIMIT ?",
        (npc_id, player_id, n),
    ).fetchall()
    return [Turn(**dict(r)) for r in reversed(rows)]
