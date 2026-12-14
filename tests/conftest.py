import pytest

from npc_dialogue import db
from npc_dialogue.api import SEED_FILE


@pytest.fixture
def conn():
    c = db.connect(":memory:")
    db.seed(c, SEED_FILE)
    yield c
    c.close()
