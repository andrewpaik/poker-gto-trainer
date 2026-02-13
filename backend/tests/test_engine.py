"""Tests for the poker engine core."""

import pytest
from app.engine.deck import Card, Deck, Rank, Suit, FULL_DECK
from app.engine.hand_evaluator import (
    evaluate_nlh_hand,
    score_to_name,
    compare_hands,
    _evaluate_5,
)
from app.engine.action import Action, ActionType, LegalAction
from app.engine.game_state import GameState, PlayerState, PlayerStatus, Street
from app.engine.betting import get_legal_actions, apply_action, validate_action


# ============================================================
# Card / Deck Tests
# ============================================================

class TestCard:
    def test_card_from_str(self):
        c = Card.from_str("Ah")
        assert c.rank == Rank.ACE
        assert c.suit == Suit.HEARTS

    def test_card_str_roundtrip(self):
        for c in FULL_DECK:
            assert Card.from_str(str(c)) == c

    def test_card_index_unique(self):
        indices = [c.index for c in FULL_DECK]
        assert len(set(indices)) == 52

    def test_invalid_card(self):
        with pytest.raises(ValueError):
            Card.from_str("XX")


class TestDeck:
    def test_full_deck_size(self):
        d = Deck()
        assert len(d) == 52

    def test_deal_reduces_size(self):
        d = Deck()
        d.deal(5)
        assert len(d) == 47

    def test_deal_too_many(self):
        d = Deck()
        with pytest.raises(ValueError):
            d.deal(53)

    def test_exclude_cards(self):
        excluded = [Card.from_str("Ah"), Card.from_str("Kh")]
        d = Deck(exclude=excluded)
        assert len(d) == 50


# ============================================================
# Hand Evaluator Tests
# ============================================================

def cards(s: str) -> list[Card]:
    """Parse space-separated card strings."""
    return [Card.from_str(x) for x in s.split()]


class TestHandEvaluator:
    def test_royal_flush(self):
        hole = cards("Ah Kh")
        community = cards("Qh Jh Th 2c 3d")
        score = evaluate_nlh_hand(hole, community)
        assert score[0] == 8  # Straight flush
        assert score_to_name(score) == "Straight Flush"

    def test_four_of_a_kind(self):
        hole = cards("Ah Ad")
        community = cards("Ac As 5h 7d 9c")
        score = evaluate_nlh_hand(hole, community)
        assert score[0] == 7
        assert score_to_name(score) == "Four of a Kind"

    def test_full_house(self):
        hole = cards("Ah Ad")
        community = cards("Ac Kh Kd 2c 3d")
        score = evaluate_nlh_hand(hole, community)
        assert score[0] == 6
        assert score_to_name(score) == "Full House"

    def test_flush(self):
        hole = cards("Ah 9h")
        community = cards("Kh 7h 3h 2c 5d")
        score = evaluate_nlh_hand(hole, community)
        assert score[0] == 5
        assert score_to_name(score) == "Flush"

    def test_straight(self):
        hole = cards("9h 8d")
        community = cards("7c 6s 5h 2d Kc")
        score = evaluate_nlh_hand(hole, community)
        assert score[0] == 4
        assert score_to_name(score) == "Straight"

    def test_ace_low_straight(self):
        hole = cards("Ah 2d")
        community = cards("3c 4s 5h 9d Kc")
        score = evaluate_nlh_hand(hole, community)
        assert score[0] == 4
        assert score[1] == Rank.FIVE  # 5-high straight

    def test_three_of_a_kind(self):
        hole = cards("Ah Ad")
        community = cards("Ac 7h 3d 2c 9s")
        score = evaluate_nlh_hand(hole, community)
        assert score[0] == 3

    def test_two_pair(self):
        hole = cards("Ah Kd")
        community = cards("Ac Kh 3d 2c 9s")
        score = evaluate_nlh_hand(hole, community)
        assert score[0] == 2

    def test_one_pair(self):
        hole = cards("Ah 9d")
        community = cards("Ac 7h 3d 2c Ks")
        score = evaluate_nlh_hand(hole, community)
        assert score[0] == 1

    def test_high_card(self):
        hole = cards("Ah 9d")
        community = cards("Kc 7h 3d 2c 5s")
        score = evaluate_nlh_hand(hole, community)
        assert score[0] == 0

    def test_compare_hands_winner(self):
        # AA vs KK on a blank board
        hands = [cards("Ah Ad"), cards("Kh Kd")]
        community = cards("2c 5s 7h 9d Tc")
        winners = compare_hands(hands, community)
        assert winners == [0]  # AA wins

    def test_compare_hands_tie(self):
        # Same kickers with community
        hands = [cards("2h 3d"), cards("2c 3s")]
        community = cards("Ah Kd Qc Jh 9s")
        winners = compare_hands(hands, community)
        assert winners == [0, 1]  # Tie

    def test_straight_beats_three_of_a_kind(self):
        hole1 = cards("9h 8d")  # Straight
        hole2 = cards("7s 7d")  # Three of a kind (with 7 on board)
        community = cards("7c 6s 5h 2d Kc")
        s1 = evaluate_nlh_hand(hole1, community)
        s2 = evaluate_nlh_hand(hole2, community)
        assert s1 > s2


# ============================================================
# Betting Logic Tests
# ============================================================

def make_game_state(
    num_players: int = 2,
    chips: int = 100,
    big_blind: int = 2,
    current_bets: list[int] | None = None,
    action_on: int = 0,
) -> GameState:
    """Helper to create a test GameState."""
    players = []
    for i in range(num_players):
        bet = current_bets[i] if current_bets else 0
        players.append(PlayerState(
            name=f"P{i}",
            seat=i,
            chips=chips - bet,
            current_bet=bet,
            total_bet=bet,
            is_human=(i == 0),
        ))
    return GameState(
        players=tuple(players),
        small_blind=big_blind // 2,
        big_blind=big_blind,
        action_on=action_on,
        current_street=Street.FLOP,
        pot=sum(current_bets) if current_bets else 0,
        last_raise_size=big_blind,
    )


class TestBetting:
    def test_no_bet_can_check_or_bet(self):
        state = make_game_state()
        legal = get_legal_actions(state)
        types = {la.type for la in legal}
        assert ActionType.CHECK in types
        assert ActionType.BET in types
        assert ActionType.FOLD not in types

    def test_facing_bet_can_fold_call_raise(self):
        state = make_game_state(current_bets=[0, 10], action_on=0)
        state = GameState(
            players=state.players,
            small_blind=1,
            big_blind=2,
            action_on=0,
            current_street=Street.FLOP,
            pot=10,
            last_raise_size=10,
        )
        legal = get_legal_actions(state)
        types = {la.type for la in legal}
        assert ActionType.FOLD in types
        assert ActionType.CALL in types
        assert ActionType.RAISE in types

    def test_apply_fold(self):
        state = make_game_state(current_bets=[0, 10], action_on=0)
        action = Action(ActionType.FOLD, 0, 0)
        new_state = apply_action(state, action)
        assert new_state.get_player(0).status == PlayerStatus.FOLDED

    def test_apply_call(self):
        state = make_game_state(current_bets=[0, 10], action_on=0)
        action = Action(ActionType.CALL, 10, 0)
        new_state = apply_action(state, action)
        p = new_state.get_player(0)
        assert p.current_bet == 10
        assert p.chips == 90

    def test_apply_bet(self):
        state = make_game_state()
        action = Action(ActionType.BET, 10, 0)
        new_state = apply_action(state, action)
        p = new_state.get_player(0)
        assert p.current_bet == 10
        assert p.chips == 90
        assert new_state.pot == 10

    def test_all_in(self):
        state = make_game_state(chips=20)
        action = Action(ActionType.ALL_IN, 20, 0)
        new_state = apply_action(state, action)
        p = new_state.get_player(0)
        assert p.chips == 0
        assert p.status == PlayerStatus.ALL_IN

    def test_validate_legal_action(self):
        state = make_game_state()
        action = Action(ActionType.CHECK, 0, 0)
        assert validate_action(state, action) is True

    def test_validate_illegal_action(self):
        state = make_game_state()
        action = Action(ActionType.FOLD, 0, 0)
        assert validate_action(state, action) is False  # Can't fold when no bet to face


# ============================================================
# Game Manager Tests (basic, synchronous where possible)
# ============================================================

class TestGameState:
    def test_active_players(self):
        state = make_game_state(num_players=3)
        assert len(state.active_players()) == 3

    def test_active_after_fold(self):
        state = make_game_state(num_players=3)
        action = Action(ActionType.FOLD, 0, 0)
        new_state = apply_action(state, action)
        assert len(new_state.active_players()) == 2

    def test_to_dict_hides_cards(self):
        players = (
            PlayerState(name="P0", seat=0, chips=100, hole_cards=(Card.from_str("Ah"), Card.from_str("Kh")), is_human=True),
            PlayerState(name="P1", seat=1, chips=100, hole_cards=(Card.from_str("2c"), Card.from_str("3c"))),
        )
        state = GameState(players=players, small_blind=1, big_blind=2)
        d = state.to_dict(viewer_seat=0)
        # Viewer's cards should be visible
        assert d["players"][0]["hole_cards"][0]["rank"] == "A"
        # Opponent's cards should be hidden
        assert d["players"][1]["hole_cards"][0]["rank"] == "?"
