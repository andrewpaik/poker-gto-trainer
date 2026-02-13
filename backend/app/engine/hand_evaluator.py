"""Hand evaluation for No-Limit Hold'em.

Uses a combination of lookup tables and direct evaluation.
Hand ranks (higher = better):
  8: Straight Flush
  7: Four of a Kind
  6: Full House
  5: Flush
  4: Straight
  3: Three of a Kind
  2: Two Pair
  1: One Pair
  0: High Card

Each hand is scored as (category, *tiebreakers) tuple for comparison.
"""

from __future__ import annotations

from itertools import combinations
from typing import Sequence

from .deck import Card, Rank


# Type alias for a hand score: (category, tiebreaker1, tiebreaker2, ...)
HandScore = tuple[int, ...]

HAND_CATEGORY_NAMES = {
    0: "High Card",
    1: "One Pair",
    2: "Two Pair",
    3: "Three of a Kind",
    4: "Straight",
    5: "Flush",
    6: "Full House",
    7: "Four of a Kind",
    8: "Straight Flush",
}


def _evaluate_5(cards: Sequence[Card]) -> HandScore:
    """Evaluate exactly 5 cards and return a comparable score tuple."""
    assert len(cards) == 5

    ranks = sorted((c.rank for c in cards), reverse=True)
    suits = [c.suit for c in cards]

    is_flush = len(set(suits)) == 1

    # Check for straight
    unique_ranks = sorted(set(ranks), reverse=True)
    is_straight = False
    straight_high = 0

    if len(unique_ranks) == 5:
        if unique_ranks[0] - unique_ranks[4] == 4:
            is_straight = True
            straight_high = unique_ranks[0]
        # Ace-low straight (A-2-3-4-5)
        elif unique_ranks == [Rank.ACE, Rank.FIVE, Rank.FOUR, Rank.THREE, Rank.TWO]:
            is_straight = True
            straight_high = Rank.FIVE  # 5-high straight

    if is_straight and is_flush:
        return (8, straight_high)

    # Count rank frequencies
    rank_counts: dict[int, int] = {}
    for r in ranks:
        rank_counts[r] = rank_counts.get(r, 0) + 1

    # Sort by (count desc, rank desc) for tiebreaking
    groups = sorted(rank_counts.items(), key=lambda x: (x[1], x[0]), reverse=True)

    counts = [g[1] for g in groups]
    group_ranks = [g[0] for g in groups]

    if counts == [4, 1]:
        return (7, group_ranks[0], group_ranks[1])

    if counts == [3, 2]:
        return (6, group_ranks[0], group_ranks[1])

    if is_flush:
        return (5, *ranks)

    if is_straight:
        return (4, straight_high)

    if counts == [3, 1, 1]:
        return (3, group_ranks[0], group_ranks[1], group_ranks[2])

    if counts == [2, 2, 1]:
        # Two pair: higher pair first
        pair_ranks = sorted([group_ranks[0], group_ranks[1]], reverse=True)
        return (2, pair_ranks[0], pair_ranks[1], group_ranks[2])

    if counts == [2, 1, 1, 1]:
        return (1, group_ranks[0], group_ranks[1], group_ranks[2], group_ranks[3])

    # High card
    return (0, *ranks)


def evaluate_nlh_hand(hole_cards: Sequence[Card], community: Sequence[Card]) -> HandScore:
    """Evaluate the best 5-card hand from 2 hole cards + up to 5 community cards.

    Returns a HandScore tuple that can be compared with > < ==.
    """
    all_cards = list(hole_cards) + list(community)
    if len(all_cards) < 5:
        raise ValueError(f"Need at least 5 cards total, got {len(all_cards)}")

    best_score: HandScore = (0,)
    for combo in combinations(all_cards, 5):
        score = _evaluate_5(combo)
        if score > best_score:
            best_score = score

    return best_score


def score_to_name(score: HandScore) -> str:
    """Convert a HandScore to a human-readable hand name."""
    return HAND_CATEGORY_NAMES.get(score[0], "Unknown")


def compare_hands(
    hands: list[Sequence[Card]],
    community: Sequence[Card],
) -> list[int]:
    """Compare multiple hands and return indices of winners (ties possible).

    Args:
        hands: list of hole card sequences (each is a list/tuple of Cards)
        community: shared community cards

    Returns:
        List of indices of winning players (multiple if tied)
    """
    scores = [evaluate_nlh_hand(h, community) for h in hands]
    best = max(scores)
    return [i for i, s in enumerate(scores) if s == best]
