from npc_dialogue import db


def test_seed_loads_three_npcs(conn):
    assert [n.id for n in db.list_npcs(conn)] == ["mara", "tobin", "sela"]


def test_relationship_starts_at_zero_and_is_clamped(conn):
    assert db.get_relationship(conn, "mara", "p1") == 0
    assert db.change_relationship(conn, "mara", "p1", 70) == 70
    assert db.change_relationship(conn, "mara", "p1", 70) == 100
    assert db.change_relationship(conn, "mara", "p1", -500) == -100


def test_relationships_are_per_player(conn):
    db.change_relationship(conn, "mara", "p1", 30)
    assert db.get_relationship(conn, "mara", "p2") == 0


def test_recall_prefers_relevant_and_important_memories(conn):
    db.add_memory(conn, "mara", "p1", "The player likes fishing.", 1)
    db.add_memory(conn, "mara", "p1", "The player's name is Ulas.", 4)
    db.add_memory(conn, "mara", "p1", "The player asked about the north pass.", 2)
    db.add_memory(conn, "mara", "p1", "The player complained about the weather.", 1)

    top = db.recall(conn, "mara", "p1", cue="What happened on the north pass?", k=2)
    texts = [m.text for m in top]
    assert "The player asked about the north pass." in texts
    assert "The player's name is Ulas." in texts


def test_memory_importance_is_clamped(conn):
    db.add_memory(conn, "mara", "p1", "x", 99)
    assert db.recall(conn, "mara", "p1", cue="")[0].importance == 5


def test_recent_turns_keeps_order_and_limit(conn):
    for i in range(12):
        db.add_turn(conn, "tobin", "p1", "player" if i % 2 == 0 else "npc", f"line {i}")
    turns = db.recent_turns(conn, "tobin", "p1", n=4)
    assert [t.text for t in turns] == ["line 8", "line 9", "line 10", "line 11"]
