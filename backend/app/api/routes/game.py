"""Game REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ...schemas.game import CreateGameRequest, CreateGameResponse, GameStateResponse
from ..websocket import create_game_session, get_game_session
from ...engine.betting import get_legal_actions

router = APIRouter(prefix="/game", tags=["game"])


@router.post("/create", response_model=CreateGameResponse)
async def create_game(request: CreateGameRequest):
    """Create a new poker game session."""
    config = {
        "variant": request.variant,
        "num_players": request.num_players,
        "buy_in": request.buy_in,
        "small_blind": request.small_blind,
        "big_blind": request.big_blind,
        "game_mode": request.game_mode,
        "difficulty": request.difficulty,
        "bot_style": request.bot_style,
        "player_name": request.player_name,
    }
    game_id = create_game_session(config)
    return CreateGameResponse(
        game_id=game_id,
        message=f"Game created. Connect via WebSocket at /ws/game/{game_id}",
    )


@router.get("/{game_id}/state", response_model=GameStateResponse)
async def get_state(game_id: str):
    """Get current game state (REST fallback)."""
    session = get_game_session(game_id)
    if not session:
        raise HTTPException(status_code=404, detail="Game not found")

    if not session.manager or not session.manager.state:
        raise HTTPException(status_code=400, detail="Game not started")

    state = session.manager.state
    legal = get_legal_actions(state) if state.action_on == 0 else []

    return GameStateResponse(
        state=state.to_dict(viewer_seat=0),
        legal_actions=[la.to_dict() for la in legal],
    )
