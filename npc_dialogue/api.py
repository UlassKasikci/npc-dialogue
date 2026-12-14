"""FastAPI app. Run with:  uvicorn npc_dialogue.api:create_app --factory"""

from __future__ import annotations

import os
from pathlib import Path

import anthropic
from fastapi import Depends, FastAPI, HTTPException, Request

from . import db, service
from .brain import Brain, NPCRefusedError, make_brain
from .models import NPC, Memory, TalkRequest, TalkResponse

SEED_FILE = Path(__file__).with_name("seed_npcs.json")


def create_app(conn=None, brain: Brain | None = None) -> FastAPI:
    app = FastAPI(title="NPC Dialogue Service", version="1.0.0")
    app.state.conn = conn or db.connect(os.environ.get("NPC_DB", "npc.db"))
    db.seed(app.state.conn, SEED_FILE)
    app.state.brain = brain or make_brain()

    def get_conn(request: Request):
        return request.app.state.conn

    @app.get("/health")
    def health():
        return {"status": "ok", "brain": type(app.state.brain).__name__}

    @app.get("/npcs", response_model=list[NPC])
    def list_npcs(conn=Depends(get_conn)):
        return db.list_npcs(conn)

    @app.get("/npcs/{npc_id}", response_model=NPC)
    def get_npc(npc_id: str, conn=Depends(get_conn)):
        npc = db.get_npc(conn, npc_id)
        if npc is None:
            raise HTTPException(404, f"No NPC called {npc_id!r}")
        return npc

    @app.get("/npcs/{npc_id}/memories", response_model=list[Memory])
    def memories(npc_id: str, player_id: str, conn=Depends(get_conn)):
        return db.recall(conn, npc_id, player_id, cue="", k=50)

    @app.post("/npcs/{npc_id}/talk", response_model=TalkResponse)
    def talk(npc_id: str, body: TalkRequest, conn=Depends(get_conn)):
        try:
            return service.talk(conn, app.state.brain, npc_id, body.player_id, body.message)
        except service.UnknownNPCError:
            raise HTTPException(404, f"No NPC called {npc_id!r}")
        except NPCRefusedError as e:
            raise HTTPException(422, str(e))
        except anthropic.RateLimitError:
            raise HTTPException(429, "The model is busy, try again shortly.")
        except anthropic.APIConnectionError:
            raise HTTPException(503, "Could not reach the model.")
        except anthropic.APIStatusError as e:
            raise HTTPException(502, f"Model error ({e.status_code}).")

    return app
