"""Immutable game state for poker."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Literal

from .action import Action
from .deck import Card


class Street(Enum):
    PREFLOP = auto()
    FLOP = auto()
    TURN = auto()
    RIVER = auto()
    SHOWDOWN = auto()


class PlayerStatus(Enum):
    ACTIVE = auto()      # In the hand, can act
    FOLDED = auto()      # Folded this hand
    ALL_IN = auto()      # All-in, can't act but still in hand
    SITTING_OUT = auto()  # Not in this hand (busted in tournament, etc.)


@dataclass(frozen=True)
class PlayerState:
    name: str
    seat: int
    chips: int
    hole_cards: tuple[Card, ...] = ()
    status: PlayerStatus = PlayerStatus.ACTIVE
    current_bet: int = 0  # Amount bet this betting round
    total_bet: int = 0    # Total amount put in pot this hand
    is_human: bool = False
    is_dealer: bool = False

    def to_dict(self, hide_cards: bool = False) -> dict:
        cards = []
        if not hide_cards and self.hole_cards:
            cards = [c.to_dict() for c in self.hole_cards]
        elif self.hole_cards:
            cards = [{"rank": "?", "suit": "?"} for _ in self.hole_cards]

        return {
            "name": self.name,
            "seat": self.seat,
            "chips": self.chips,
            "hole_cards": cards,
            "status": self.status.name.lower(),
            "current_bet": self.current_bet,
            "total_bet": self.total_bet,
            "is_human": self.is_human,
            "is_dealer": self.is_dealer,
        }


@dataclass(frozen=True)
class SidePot:
    amount: int
    eligible_players: tuple[int, ...]  # seat indices


@dataclass(frozen=True)
class GameState:
    """Immutable snapshot of the game at a point in time."""

    variant: Literal["nlh", "plo"] = "nlh"
    players: tuple[PlayerState, ...] = ()
    community_cards: tuple[Card, ...] = ()
    pot: int = 0
    side_pots: tuple[SidePot, ...] = ()
    current_street: Street = Street.PREFLOP
    action_on: int = -1  # Seat index of player to act (-1 if no action needed)
    dealer_seat: int = 0
    small_blind: int = 0
    big_blind: int = 0
    min_raise: int = 0  # Minimum raise TO amount
    last_raise_size: int = 0
    last_aggressor: int = -1
    hand_number: int = 0
    action_history: tuple[Action, ...] = ()  # Full history for this hand

    # Game mode
    game_mode: Literal["cash", "tournament"] = "cash"
    buy_in: int = 0

    def get_player(self, seat: int) -> PlayerState | None:
        for p in self.players:
            if p.seat == seat:
                return p
        return None

    def active_players(self) -> list[PlayerState]:
        """Players still in the hand (ACTIVE or ALL_IN)."""
        return [p for p in self.players if p.status in (PlayerStatus.ACTIVE, PlayerStatus.ALL_IN)]

    def players_who_can_act(self) -> list[PlayerState]:
        """Players who can still take actions (ACTIVE only, not ALL_IN)."""
        return [p for p in self.players if p.status == PlayerStatus.ACTIVE]

    def to_dict(self, viewer_seat: int = -1) -> dict:
        """Serialize state for a specific viewer (hides other players' cards)."""
        players_data = []
        for p in self.players:
            hide = (viewer_seat >= 0
                    and p.seat != viewer_seat
                    and self.current_street != Street.SHOWDOWN)
            players_data.append(p.to_dict(hide_cards=hide))

        return {
            "variant": self.variant,
            "players": players_data,
            "community_cards": [c.to_dict() for c in self.community_cards],
            "pot": self.pot,
            "side_pots": [{"amount": sp.amount, "eligible": list(sp.eligible_players)}
                          for sp in self.side_pots],
            "current_street": self.current_street.name.lower(),
            "action_on": self.action_on,
            "dealer_seat": self.dealer_seat,
            "small_blind": self.small_blind,
            "big_blind": self.big_blind,
            "min_raise": self.min_raise,
            "hand_number": self.hand_number,
            "game_mode": self.game_mode,
        }
