"""Pydantic schemas for game API."""

from __future__ import annotations

from pydantic import BaseModel, Field
from typing import Literal


class CreateGameRequest(BaseModel):
    variant: Literal["nlh", "plo"] = "nlh"
    num_players: int = Field(default=6, ge=2, le=9)
    buy_in: int = Field(default=200, ge=1)
    small_blind: int = Field(default=1, ge=1)
    big_blind: int = Field(default=2, ge=1)
    game_mode: Literal["cash", "tournament"] = "cash"
    difficulty: Literal["beginner", "intermediate", "advanced", "gto"] = "intermediate"
    bot_style: Literal["gto", "mixed", "aggressive", "passive"] = "mixed"
    player_name: str = "Player"


class CreateGameResponse(BaseModel):
    game_id: str
    message: str


class GameActionRequest(BaseModel):
    action_type: Literal["fold", "check", "call", "bet", "raise", "all_in"]
    amount: int = 0


class GameStateResponse(BaseModel):
    state: dict
    legal_actions: list[dict] = []
