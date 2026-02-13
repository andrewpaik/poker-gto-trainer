"""Poker action types and validation."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto


class ActionType(Enum):
    FOLD = auto()
    CHECK = auto()
    CALL = auto()
    BET = auto()
    RAISE = auto()
    ALL_IN = auto()
    # Forced actions
    POST_SMALL_BLIND = auto()
    POST_BIG_BLIND = auto()


@dataclass(frozen=True)
class Action:
    type: ActionType
    amount: int = 0  # chip amount (0 for fold/check)
    player_idx: int = -1

    def to_dict(self) -> dict:
        return {
            "type": self.type.name.lower(),
            "amount": self.amount,
            "player_idx": self.player_idx,
        }

    def __str__(self) -> str:
        if self.type in (ActionType.FOLD, ActionType.CHECK):
            return self.type.name.lower()
        return f"{self.type.name.lower()} {self.amount}"


@dataclass(frozen=True)
class LegalAction:
    """Represents a legal action with min/max amounts for sizing."""
    type: ActionType
    min_amount: int = 0
    max_amount: int = 0

    def to_dict(self) -> dict:
        return {
            "type": self.type.name.lower(),
            "min_amount": self.min_amount,
            "max_amount": self.max_amount,
        }
