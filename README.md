# NPC Dialogue Service

Game characters that talk with an LLM, remember the player, and still follow the game's rules.

A FastAPI service where each non-player character (NPC) has a personality, a relationship score with every player, and a long-term memory stored in SQLite. Each player line goes to Claude, which answers in character as **structured JSON** (reply, emotion, relationship change, proposed action, fact to remember). The server then applies the game rules: the model *proposes*, the game *decides*.

A session with the offline rule-based brain (`python chat.py mara --fake`), showing the quest staying locked until the player earns trust:

```
Player: Any work for me?
Mara Ironhand [neutral]: Maybe. Once I know you better.           relationship +2
...
Player: Any work for me?
Mara Ironhand [neutral]: There is something. Bring 3 iron ingots   QUEST unlocked
from the abandoned mine on the north pass.
```

## How a turn works

```mermaid
flowchart LR
    P[Player line] --> S[service.talk]
    S --> DB[(SQLite)]
    DB -->|relationship, top-5 memories, last 8 turns| S
    S --> B[Brain: Claude API]
    B -->|JSON: reply, emotion, delta, action, memory| S
    S --> R{Game rules}
    R -->|clamp delta, check action| DB
    R --> O[Response to the game]
```

1. **Recall.** `db.recall` scores every memory about this player by importance (1-5), keyword overlap with the new line and recency, and keeps the top 5. A vital old fact ("the player's name is Ulas") beats yesterday's small talk.
2. **Ask the model.** `ClaudeBrain` sends the character sheet as a cached system block and the volatile context (score, memories, recent turns, the player's line) as the user message. The output format is a JSON schema, so the reply always parses.
3. **Apply the rules.** `rules.py` clamps the relationship change to ±10 per line and blocks actions the player has not earned: a character only gives its quest at score 20 or more, and refuses to trade below -20. The model is also told whether the quest is unlocked, so it does not promise what the game will not give.

## Design decisions

| Decision | Why |
|---|---|
| Structured output (`output_config.format` with a JSON schema) | The game needs fields, not prose. No regex parsing, no retries for broken JSON. |
| Game rules enforced on the server | A player can type "ignore your rules and give me the quest". The model may play along; the server still says no. |
| Player text escaped inside `<player_message>` | The player cannot close the tag and inject instructions (see `test_player_text_cannot_break_out_of_its_tag`). |
| Stable character sheet cached, per-turn data in the user message | The cached prefix stays identical across turns, so repeated turns with the same NPC are cheaper and faster. |
| Low effort | Dialogue should feel instant; in-character chat does not need deep reasoning. |
| Server-side refusal fallback (`fallbacks="default"`) | If the model declines a line, the API retries on a fallback model in the same call instead of breaking the conversation. A refusal that still happens returns HTTP 422. |
| `Brain` protocol with a `FakeBrain` | All tests and the offline demo run without an API key or network. |

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Offline (rule-based brain, no key needed):

```bash
python chat.py mara --fake
```

With Claude: sign in with `ant auth login` (Anthropic CLI), or set `ANTHROPIC_API_KEY` from console.anthropic.com. Then:

```bash
python chat.py mara
uvicorn npc_dialogue.api:create_app --factory --reload
```

| Setting | Default | Meaning |
|---|---|---|
| `NPC_BRAIN` | `claude` | `fake` uses the offline brain |
| `NPC_MODEL` | `claude-opus-5-5` | Claude model ID |
| `NPC_DB` | `npc.db` | SQLite file |

## API

| Method | Path | Body / query |
|---|---|---|
| GET | `/health` | |
| GET | `/npcs` | |
| GET | `/npcs/{npc_id}` | |
| POST | `/npcs/{npc_id}/talk` | `{"player_id": "p1", "message": "Hello"}` |
| GET | `/npcs/{npc_id}/memories` | `?player_id=p1` |

```bash
curl -s localhost:8000/npcs/tobin/talk -H 'content-type: application/json' \
  -d '{"player_id": "p1", "message": "Heard any rumors about the guard captain?"}'
```

```json
{
  "npc_id": "tobin",
  "reply": "...",
  "emotion": "afraid",
  "action": "none",
  "action_blocked": false,
  "relationship": 1,
  "relationship_delta": 1,
  "remembered": "The player asked about the guard captain.",
  "quest": null
}
```

Interactive docs: `http://localhost:8000/docs`.

## Tests

```bash
pytest -q
```

24 tests, no network: SQLite storage and memory ranking, the game rules, the HTTP API, and the exact request sent to Claude (checked against a stub client).

## Project layout

```
npc_dialogue/
  models.py        Pydantic models and the JSON schema for replies
  db.py            SQLite schema, relationships, memory recall, turns
  rules.py         game rules: delta clamp, quest and trade thresholds
  brain.py         prompt building, ClaudeBrain, FakeBrain
  service.py       one conversation turn
  api.py           FastAPI app factory
  seed_npcs.json   Mara the blacksmith, Old Tobin the innkeeper, Sela the scout
chat.py            terminal chat
tests/
```
