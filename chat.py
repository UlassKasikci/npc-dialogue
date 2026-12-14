"""Talk to an NPC in the terminal.

    python chat.py mara            # uses Claude (needs credentials)
    python chat.py mara --fake     # offline, rule-based brain
"""

from __future__ import annotations

import argparse

from npc_dialogue import db, service
from npc_dialogue.api import SEED_FILE
from npc_dialogue.brain import ClaudeBrain, FakeBrain


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("npc", help="mara, tobin or sela")
    parser.add_argument("--player", default="player1")
    parser.add_argument("--db", default="npc.db")
    parser.add_argument("--fake", action="store_true", help="use the offline brain")
    args = parser.parse_args()

    conn = db.connect(args.db)
    db.seed(conn, SEED_FILE)
    npc = db.get_npc(conn, args.npc)
    if npc is None:
        names = ", ".join(n.id for n in db.list_npcs(conn))
        raise SystemExit(f"Unknown NPC {args.npc!r}. Try one of: {names}")
    brain = FakeBrain() if args.fake else ClaudeBrain()

    print(f"{npc.name} ({npc.role}): {npc.greeting}   [empty line to leave]")
    while line := input("> ").strip():
        r = service.talk(conn, brain, npc.id, args.player, line)
        print(f"{npc.name} [{r.emotion.value}]: {r.reply}")
        notes = [f"relationship {r.relationship:+d} ({r.relationship_delta:+d})"]
        if r.remembered:
            notes.append(f"remembers: {r.remembered}")
        if r.quest:
            notes.append(f"QUEST: {r.quest}")
        if r.action_blocked:
            notes.append("wanted to act, but does not trust you enough yet")
        print("   " + " | ".join(notes))


if __name__ == "__main__":
    main()
