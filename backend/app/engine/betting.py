"""Betting logic for No-Limit and Pot-Limit poker."""

from __future__ import annotations

from dataclasses import replace
from typing import Literal

from .action import Action, ActionType, LegalAction
from .game_state import GameState, PlayerState, PlayerStatus, SidePot


def get_legal_actions(state: GameState) -> list[LegalAction]:
    """Determine legal actions for the player whose turn it is."""
    if state.action_on < 0:
        return []

    player = state.get_player(state.action_on)
    if player is None or player.status != PlayerStatus.ACTIVE:
        return []

    actions: list[LegalAction] = []

    # Fold is always available when facing a bet
    highest_bet = max(p.current_bet for p in state.players)
    amount_to_call = highest_bet - player.current_bet

    if amount_to_call > 0:
        actions.append(LegalAction(type=ActionType.FOLD))

        # Call
        call_amount = min(amount_to_call, player.chips)
        if call_amount == player.chips:
            actions.append(LegalAction(type=ActionType.ALL_IN, min_amount=call_amount, max_amount=call_amount))
        else:
            actions.append(LegalAction(type=ActionType.CALL, min_amount=call_amount, max_amount=call_amount))

        # Raise (if player has enough chips)
        if player.chips > amount_to_call:
            min_raise_to = highest_bet + max(state.last_raise_size, state.big_blind)
            min_raise_amount = min_raise_to - player.current_bet

            if state.variant == "plo":
                # Pot-limit: max raise = pot + call + call again
                pot_after_call = state.pot + amount_to_call
                max_raise_to = highest_bet + pot_after_call + amount_to_call
                max_raise_amount = max_raise_to - player.current_bet
                max_raise_amount = min(max_raise_amount, player.chips)
            else:
                # No-limit: max = all-in
                max_raise_amount = player.chips

            if min_raise_amount > player.chips:
                # Can only go all-in for less than a min-raise
                actions.append(LegalAction(
                    type=ActionType.ALL_IN,
                    min_amount=player.chips,
                    max_amount=player.chips,
                ))
            else:
                actions.append(LegalAction(
                    type=ActionType.RAISE,
                    min_amount=min_raise_amount,
                    max_amount=max_raise_amount,
                ))
    else:
        # No bet to face
        actions.append(LegalAction(type=ActionType.CHECK))

        # Bet
        min_bet = state.big_blind
        if state.variant == "plo":
            max_bet = min(state.pot + state.pot, player.chips)  # Pot-limit
        else:
            max_bet = player.chips

        if player.chips >= min_bet:
            if player.chips == min_bet:
                actions.append(LegalAction(type=ActionType.ALL_IN, min_amount=min_bet, max_amount=min_bet))
            else:
                actions.append(LegalAction(
                    type=ActionType.BET,
                    min_amount=min_bet,
                    max_amount=max_bet,
                ))
        elif player.chips > 0:
            actions.append(LegalAction(
                type=ActionType.ALL_IN,
                min_amount=player.chips,
                max_amount=player.chips,
            ))

    return actions


def validate_action(state: GameState, action: Action) -> bool:
    """Check if an action is legal in the current state."""
    legal = get_legal_actions(state)
    legal_types = {la.type for la in legal}

    if action.type == ActionType.ALL_IN:
        return ActionType.ALL_IN in legal_types

    if action.type not in legal_types:
        return False

    if action.type in (ActionType.BET, ActionType.RAISE):
        matching = [la for la in legal if la.type == action.type]
        if not matching:
            return False
        la = matching[0]
        return la.min_amount <= action.amount <= la.max_amount

    return True


def apply_action(state: GameState, action: Action) -> GameState:
    """Apply an action to produce a new GameState.

    Does NOT advance streets or deal cards - that's the game manager's job.
    """
    player = state.get_player(action.player_idx)
    if player is None:
        raise ValueError(f"No player at seat {action.player_idx}")

    players = list(state.players)
    idx = next(i for i, p in enumerate(state.players) if p.seat == action.player_idx)

    new_pot = state.pot
    new_min_raise = state.min_raise
    new_last_raise_size = state.last_raise_size
    new_last_aggressor = state.last_aggressor

    if action.type == ActionType.FOLD:
        players[idx] = replace(player, status=PlayerStatus.FOLDED)

    elif action.type == ActionType.CHECK:
        pass  # Nothing changes

    elif action.type == ActionType.CALL:
        highest_bet = max(p.current_bet for p in state.players)
        call_amount = min(highest_bet - player.current_bet, player.chips)
        new_chips = player.chips - call_amount
        players[idx] = replace(
            player,
            chips=new_chips,
            current_bet=player.current_bet + call_amount,
            total_bet=player.total_bet + call_amount,
            status=PlayerStatus.ALL_IN if new_chips == 0 else PlayerStatus.ACTIVE,
        )
        new_pot += call_amount

    elif action.type in (ActionType.BET, ActionType.RAISE):
        amount = action.amount
        new_chips = player.chips - amount
        new_current_bet = player.current_bet + amount
        raise_size = new_current_bet - max(p.current_bet for p in state.players)
        if raise_size > 0:
            new_last_raise_size = raise_size
        new_last_aggressor = action.player_idx
        players[idx] = replace(
            player,
            chips=new_chips,
            current_bet=new_current_bet,
            total_bet=player.total_bet + amount,
            status=PlayerStatus.ALL_IN if new_chips == 0 else PlayerStatus.ACTIVE,
        )
        new_pot += amount

    elif action.type == ActionType.ALL_IN:
        amount = player.chips
        new_current_bet = player.current_bet + amount
        raise_size = new_current_bet - max(p.current_bet for p in state.players)
        if raise_size > 0:
            new_last_raise_size = max(new_last_raise_size, raise_size)
            new_last_aggressor = action.player_idx
        players[idx] = replace(
            player,
            chips=0,
            current_bet=new_current_bet,
            total_bet=player.total_bet + amount,
            status=PlayerStatus.ALL_IN,
        )
        new_pot += amount

    elif action.type in (ActionType.POST_SMALL_BLIND, ActionType.POST_BIG_BLIND):
        amount = action.amount
        actual = min(amount, player.chips)
        new_chips = player.chips - actual
        players[idx] = replace(
            player,
            chips=new_chips,
            current_bet=actual,
            total_bet=actual,
            status=PlayerStatus.ALL_IN if new_chips == 0 else PlayerStatus.ACTIVE,
        )
        new_pot += actual

    new_history = state.action_history + (action,)

    return GameState(
        variant=state.variant,
        players=tuple(players),
        community_cards=state.community_cards,
        pot=new_pot,
        side_pots=state.side_pots,
        current_street=state.current_street,
        action_on=state.action_on,  # Game manager will advance this
        dealer_seat=state.dealer_seat,
        small_blind=state.small_blind,
        big_blind=state.big_blind,
        min_raise=new_min_raise,
        last_raise_size=new_last_raise_size,
        last_aggressor=new_last_aggressor,
        hand_number=state.hand_number,
        action_history=new_history,
        game_mode=state.game_mode,
        buy_in=state.buy_in,
    )


def calculate_side_pots(state: GameState) -> tuple[SidePot, ...]:
    """Calculate side pots when one or more players are all-in.

    Returns a tuple of SidePots ordered from main pot to highest side pot.
    """
    active = [p for p in state.players if p.status in (PlayerStatus.ACTIVE, PlayerStatus.ALL_IN)]
    if not active:
        return ()

    # Get unique bet levels from all-in players
    bet_levels = sorted(set(p.total_bet for p in active if p.status == PlayerStatus.ALL_IN))
    if not bet_levels or (len(bet_levels) == 1 and all(p.total_bet >= bet_levels[0] for p in active)):
        # No side pots needed if nobody is all-in or everyone has the same bet
        all_active = [p for p in state.players if p.status != PlayerStatus.FOLDED]
        if all(p.total_bet == all_active[0].total_bet for p in all_active):
            return ()

    # Build pots level by level
    pots: list[SidePot] = []
    prev_level = 0
    all_contributing = [p for p in state.players if p.total_bet > 0]

    for level in bet_levels:
        amount = 0
        eligible = []
        for p in all_contributing:
            contribution = min(p.total_bet, level) - min(p.total_bet, prev_level)
            amount += contribution
            if p.status in (PlayerStatus.ACTIVE, PlayerStatus.ALL_IN) and p.total_bet >= level:
                eligible.append(p.seat)

        if amount > 0:
            pots.append(SidePot(amount=amount, eligible_players=tuple(eligible)))
        prev_level = level

    # Remaining bets above the highest all-in level
    remaining = 0
    eligible = []
    for p in all_contributing:
        contribution = p.total_bet - min(p.total_bet, prev_level)
        remaining += contribution
        if p.status == PlayerStatus.ACTIVE and p.total_bet > prev_level:
            eligible.append(p.seat)

    if remaining > 0 and eligible:
        pots.append(SidePot(amount=remaining, eligible_players=tuple(eligible)))

    return tuple(pots)
