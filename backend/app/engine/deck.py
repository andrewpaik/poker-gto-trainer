"""Card and Deck representations for poker."""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import IntEnum
from typing import Sequence


class Suit(IntEnum):
    CLUBS = 0
    DIAMONDS = 1
    HEARTS = 2
    SPADES = 3


class Rank(IntEnum):
    TWO = 2
    THREE = 3
    FOUR = 4
    FIVE = 5
    SIX = 6
    SEVEN = 7
    EIGHT = 8
    NINE = 9
    TEN = 10
    JACK = 11
    QUEEN = 12
    KING = 13
    ACE = 14


SUIT_SYMBOLS = {Suit.CLUBS: "c", Suit.DIAMONDS: "d", Suit.HEARTS: "h", Suit.SPADES: "s"}
RANK_SYMBOLS = {
    Rank.TWO: "2", Rank.THREE: "3", Rank.FOUR: "4", Rank.FIVE: "5",
    Rank.SIX: "6", Rank.SEVEN: "7", Rank.EIGHT: "8", Rank.NINE: "9",
    Rank.TEN: "T", Rank.JACK: "J", Rank.QUEEN: "Q", Rank.KING: "K",
    Rank.ACE: "A",
}
SYMBOL_TO_RANK = {v: k for k, v in RANK_SYMBOLS.items()}
SYMBOL_TO_SUIT = {v: k for k, v in SUIT_SYMBOLS.items()}


@dataclass(frozen=True, slots=True)
class Card:
    rank: Rank
    suit: Suit

    def __str__(self) -> str:
        return f"{RANK_SYMBOLS[self.rank]}{SUIT_SYMBOLS[self.suit]}"

    def __repr__(self) -> str:
        return f"Card('{self}')"

    def to_dict(self) -> dict:
        return {"rank": RANK_SYMBOLS[self.rank], "suit": SUIT_SYMBOLS[self.suit]}

    @classmethod
    def from_str(cls, s: str) -> Card:
        """Parse a card from string like 'Ah', 'Td', '2c'."""
        if len(s) != 2:
            raise ValueError(f"Invalid card string: {s}")
        rank = SYMBOL_TO_RANK.get(s[0].upper())
        suit = SYMBOL_TO_SUIT.get(s[1].lower())
        if rank is None or suit is None:
            raise ValueError(f"Invalid card string: {s}")
        return cls(rank=rank, suit=suit)

    @property
    def index(self) -> int:
        """Unique index 0-51 for lookup tables."""
        return (self.rank - 2) * 4 + self.suit


# Pre-build the full 52-card deck as a tuple for reuse
FULL_DECK: tuple[Card, ...] = tuple(
    Card(rank=Rank(r), suit=Suit(s))
    for r in range(2, 15)
    for s in range(4)
)


class Deck:
    """A shuffleable deck of cards."""

    def __init__(self, exclude: Sequence[Card] = ()) -> None:
        excluded = set(exclude)
        self._cards = [c for c in FULL_DECK if c not in excluded]
        random.shuffle(self._cards)

    def deal(self, n: int = 1) -> list[Card]:
        if n > len(self._cards):
            raise ValueError(f"Cannot deal {n} cards, only {len(self._cards)} remain")
        dealt = self._cards[:n]
        self._cards = self._cards[n:]
        return dealt

    def __len__(self) -> int:
        return len(self._cards)
