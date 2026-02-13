"""Game manager orchestrating the poker hand flow."""

from __future__ import annotations

import asyncio
import random
from dataclasses import replace
from typing import Callable, Awaitable

from .action import Action, ActionType, LegalAction
from .betting import apply_action, calculate_side_pots, get_legal_actions
from .deck import Card, Deck
from .game_state import GameState, PlayerState, PlayerStatus, SidePot, Street
from .hand_evaluator import compare_hands, evaluate_nlh_hand, score_to_name


class GameManager:
    """Manages a poker table, dealing hands and coordinating play.

    Works with callbacks for human input and bot decision-making.
    Emits events via an async callback for real-time updates.
    """

    def __init__(
        self,
        variant: str = "nlh",
        small_blind: int = 1,
        big_blind: int = 2,
        buy_in: int = 200,
        game_mode: str = "cash",
    ):
        self.variant = variant
        self.small_blind = small_blind
        self.big_blind = big_blind
        self.buy_in = buy_in
        self.game_mode = game_mode
        self.state: GameState | None = None
        self.hand_number = 0
        self.dealer_seat = 0
        self.deck: Deck | None = None

        # Callbacks
        self._get_human_action: Callable[[GameState, list[LegalAction]], Awaitable[Action]] | None = None
        self._get_bot_action: Callable[[GameState, list[LegalAction], int], Awaitable[Action]] | None = None
        self._emit_event: Callable[[str, dict], Awaitable[None]] | None = None

    def set_callbacks(
        self,
        get_human_action: Callable[[GameState, list[LegalAction]], Awaitable[Action]],
        get_bot_action: Callable[[GameState, list[LegalAction], int], Awaitable[Action]],
        emit_event: Callable[[str, dict], Awaitable[None]],
    ):
        self._get_human_action = get_human_action
        self._get_bot_action = get_bot_action
        self._emit_event = emit_event

    async def emit(self, event_type: str, data: dict | None = None):
        if self._emit_event:
            await self._emit_event(event_type, data or {})

    def add_players(self, player_configs: list[dict]):
        """Initialize players at the table.

        player_configs: list of dicts with keys: name, seat, is_human, chips (optional)
        """
        players = []
        for cfg in player_configs:
            players.append(PlayerState(
                name=cfg["name"],
                seat=cfg["seat"],
                chips=cfg.get("chips", self.buy_in),
                is_human=cfg.get("is_human", False),
            ))
        self.state = GameState(
            variant=self.variant,
            players=tuple(players),
            small_blind=self.small_blind,
            big_blind=self.big_blind,
            game_mode=self.game_mode,
            buy_in=self.buy_in,
        )

    async def play_hand(self) -> dict:
        """Play a complete hand. Returns hand result summary."""
        if self.state is None:
            raise RuntimeError("No players at the table")

        self.hand_number += 1

        # Reset players for new hand
        players = []
        for p in self.state.players:
            if p.chips > 0:
                players.append(replace(
                    p,
                    hole_cards=(),
                    status=PlayerStatus.ACTIVE,
                    current_bet=0,
                    total_bet=0,
                    is_dealer=(p.seat == self.dealer_seat),
                ))
            else:
                players.append(replace(
                    p,
                    hole_cards=(),
                    status=PlayerStatus.SITTING_OUT,
                    current_bet=0,
                    total_bet=0,
                    is_dealer=False,
                ))

        active_seats = [p.seat for p in players if p.status == PlayerStatus.ACTIVE]
        if len(active_seats) < 2:
            return {"error": "Not enough players"}

        self.state = GameState(
            variant=self.variant,
            players=tuple(players),
            small_blind=self.small_blind,
            big_blind=self.big_blind,
            dealer_seat=self.dealer_seat,
            hand_number=self.hand_number,
            game_mode=self.game_mode,
            buy_in=self.buy_in,
            current_street=Street.PREFLOP,
        )

        # Deal hole cards
        self.deck = Deck()
        num_hole_cards = 4 if self.variant == "plo" else 2

        new_players = list(self.state.players)
        for i, p in enumerate(new_players):
            if p.status == PlayerStatus.ACTIVE:
                cards = tuple(self.deck.deal(num_hole_cards))
                new_players[i] = replace(p, hole_cards=cards)
        self.state = replace(self.state, players=tuple(new_players))

        # Reset hand action log for GTO analysis
        self._hand_action_log: list[dict] = []

        # Post blinds
        self.state = self._post_blinds()
        await self.emit("new_hand", {
            "hand_number": self.hand_number,
            "dealer_seat": self.dealer_seat,
        })

        # Preflop betting
        self.state = self._set_preflop_action()
        hand_over = await self._run_betting_round()

        if not hand_over:
            # Flop
            flop = tuple(self.deck.deal(3))
            self.state = replace(
                self.state,
                community_cards=flop,
                current_street=Street.FLOP,
            )
            await self.emit("street_dealt", {
                "street": "flop",
                "cards": [c.to_dict() for c in flop],
            })
            self.state = self._reset_for_new_street()
            hand_over = await self._run_betting_round()

        if not hand_over:
            # Turn
            turn_card = self.deck.deal(1)[0]
            self.state = replace(
                self.state,
                community_cards=self.state.community_cards + (turn_card,),
                current_street=Street.TURN,
            )
            await self.emit("street_dealt", {
                "street": "turn",
                "cards": [turn_card.to_dict()],
            })
            self.state = self._reset_for_new_street()
            hand_over = await self._run_betting_round()

        if not hand_over:
            # River
            river_card = self.deck.deal(1)[0]
            self.state = replace(
                self.state,
                community_cards=self.state.community_cards + (river_card,),
                current_street=Street.RIVER,
            )
            await self.emit("street_dealt", {
                "street": "river",
                "cards": [river_card.to_dict()],
            })
            self.state = self._reset_for_new_street()
            await self._run_betting_round()

        # Showdown / distribute pot
        result = self._resolve_hand()
        self.state = replace(self.state, current_street=Street.SHOWDOWN)

        # Include revealed state (all cards visible) in showdown event
        result["revealed_state"] = self.state.to_dict(viewer_seat=-1)
        await self.emit("showdown", result)

        # Emit GTO hand analysis
        analysis = self._build_hand_analysis()
        if analysis:
            await self.emit("hand_analysis", {"analysis": analysis})

        # Advance dealer
        self._advance_dealer()

        return result

    def _post_blinds(self) -> GameState:
        """Post small and big blinds."""
        active = [p for p in self.state.players if p.status == PlayerStatus.ACTIVE]
        active_seats = [p.seat for p in active]

        if len(active_seats) == 2:
            # Heads-up: dealer posts SB, other posts BB
            sb_seat = self.dealer_seat
            bb_idx = (active_seats.index(sb_seat) + 1) % len(active_seats)
            bb_seat = active_seats[bb_idx]
        else:
            dealer_idx = active_seats.index(self.dealer_seat) if self.dealer_seat in active_seats else 0
            sb_idx = (dealer_idx + 1) % len(active_seats)
            bb_idx = (dealer_idx + 2) % len(active_seats)
            sb_seat = active_seats[sb_idx]
            bb_seat = active_seats[bb_idx]

        state = self.state
        sb_action = Action(ActionType.POST_SMALL_BLIND, self.small_blind, sb_seat)
        state = apply_action(state, sb_action)

        bb_action = Action(ActionType.POST_BIG_BLIND, self.big_blind, bb_seat)
        state = apply_action(state, bb_action)

        return replace(state, last_raise_size=self.big_blind)

    def _set_preflop_action(self) -> GameState:
        """Set action to the player after the big blind (UTG)."""
        active = [p for p in self.state.players if p.status == PlayerStatus.ACTIVE]
        active_seats = [p.seat for p in active]

        if len(active_seats) == 2:
            # Heads-up: dealer/SB acts first preflop
            first_to_act = self.dealer_seat
        else:
            dealer_idx = active_seats.index(self.dealer_seat) if self.dealer_seat in active_seats else 0
            utg_idx = (dealer_idx + 3) % len(active_seats)
            first_to_act = active_seats[utg_idx]

        return replace(
            self.state,
            action_on=first_to_act,
            min_raise=self.big_blind * 2,
        )

    def _reset_for_new_street(self) -> GameState:
        """Reset betting for a new street. Action starts left of dealer."""
        players = list(self.state.players)
        for i, p in enumerate(players):
            if p.status in (PlayerStatus.ACTIVE, PlayerStatus.ALL_IN):
                players[i] = replace(p, current_bet=0)

        active = [p for p in players if p.status == PlayerStatus.ACTIVE]
        if not active:
            return replace(
                self.state,
                players=tuple(players),
                action_on=-1,
                last_raise_size=0,
                last_aggressor=-1,
            )

        active_seats = [p.seat for p in active]
        # First to act is left of dealer
        dealer_idx = 0
        for i, s in enumerate(active_seats):
            if s > self.dealer_seat:
                dealer_idx = i
                break
        first_seat = active_seats[dealer_idx % len(active_seats)]

        return replace(
            self.state,
            players=tuple(players),
            action_on=first_seat,
            min_raise=self.big_blind,
            last_raise_size=0,
            last_aggressor=-1,
        )

    async def _run_betting_round(self) -> bool:
        """Run a complete betting round. Returns True if hand is over (one player left)."""
        if self.state.action_on < 0:
            return self._is_hand_over()

        players_acted: set[int] = set()
        last_raiser = -1

        while True:
            active = self.state.players_who_can_act()
            if len(active) <= 1:
                return self._is_hand_over()

            # Safety: check if round is already complete before prompting
            if self._betting_round_complete(players_acted, last_raiser):
                return False

            current_seat = self.state.action_on
            player = self.state.get_player(current_seat)

            if player is None or player.status != PlayerStatus.ACTIVE:
                self.state = self._advance_action()
                if self._betting_round_complete(players_acted, last_raiser):
                    return False
                continue

            legal = get_legal_actions(self.state)
            if not legal:
                self.state = self._advance_action()
                if self._betting_round_complete(players_acted, last_raiser):
                    return False
                continue

            # Get action from human or bot
            if player.is_human:
                action = await self._get_human_action(self.state, legal)
            else:
                # Mask state: bot only sees its own hole cards
                masked_players = tuple(
                    p if p.seat == current_seat else replace(p, hole_cards=())
                    for p in self.state.players
                )
                masked_state = replace(self.state, players=masked_players)
                action = await self._get_bot_action(masked_state, legal, current_seat)

            action = replace(action, player_idx=current_seat)

            # Log human actions for GTO analysis
            if player.is_human:
                highest_bet = max(p.current_bet for p in self.state.players)
                self._hand_action_log.append({
                    "street": self.state.current_street.name.lower(),
                    "action": action.type.name.lower(),
                    "amount": action.amount,
                    "pot": self.state.pot,
                    "to_call": highest_bet - player.current_bet,
                    "highest_bet": highest_bet,
                    "player_current_bet": player.current_bet,
                    "player_chips": player.chips,
                    "big_blind": self.big_blind,
                    "num_active": len(self.state.active_players()),
                    "legal_actions": [la.type.name.lower() for la in legal],
                    "hole_cards": player.hole_cards,
                    "community_cards": self.state.community_cards,
                })

            # Apply action
            self.state = apply_action(self.state, action)
            players_acted.add(current_seat)

            await self.emit("player_acted", {
                "seat": current_seat,
                "action": action.to_dict(),
            })

            if action.type in (ActionType.BET, ActionType.RAISE):
                last_raiser = current_seat
                players_acted = {current_seat}  # Everyone needs to act again

            if action.type == ActionType.ALL_IN:
                # Check if this was a raise
                highest_bet = max(p.current_bet for p in self.state.players)
                if player.current_bet + player.chips >= highest_bet:
                    # Could be a raise - reset acted set if it was
                    pass

            # Check if hand is over
            if self._is_hand_over():
                return True

            # Advance action
            self.state = self._advance_action()

            if self._betting_round_complete(players_acted, last_raiser):
                return False

    def _betting_round_complete(self, players_acted: set[int], last_raiser: int) -> bool:
        """Check if the betting round is complete."""
        active = self.state.players_who_can_act()
        if len(active) <= 1:
            return True

        highest_bet = max(p.current_bet for p in self.state.players)

        for p in active:
            if p.seat not in players_acted:
                return False
            if p.current_bet < highest_bet:
                return False

        return True

    def _is_hand_over(self) -> bool:
        """Check if only one non-folded player remains."""
        active = self.state.active_players()
        return len(active) <= 1

    def _advance_action(self) -> GameState:
        """Move action_on to the next active player."""
        active = self.state.players_who_can_act()
        if not active:
            return replace(self.state, action_on=-1)

        active_seats = [p.seat for p in active]
        current = self.state.action_on

        if current in active_seats:
            current_idx = active_seats.index(current)
            next_idx = (current_idx + 1) % len(active_seats)
            return replace(self.state, action_on=active_seats[next_idx])

        # Current player folded or went all-in — find the next active seat
        # after this one in table order (wrapping around).
        for s in active_seats:
            if s > current:
                return replace(self.state, action_on=s)
        # Wrap around to the lowest active seat
        return replace(self.state, action_on=active_seats[0])

    def _resolve_hand(self) -> dict:
        """Determine winners and distribute pot."""
        active = self.state.active_players()

        if len(active) == 1:
            # Everyone else folded
            winner = active[0]
            winnings = self.state.pot
            players = list(self.state.players)
            idx = next(i for i, p in enumerate(players) if p.seat == winner.seat)
            players[idx] = replace(players[idx], chips=players[idx].chips + winnings)
            self.state = replace(self.state, players=tuple(players), pot=0)

            return {
                "winners": [{"seat": winner.seat, "name": winner.name,
                             "amount": winnings, "hand": "Last player standing"}],
                "pot": winnings,
            }

        # Showdown - evaluate hands
        community = self.state.community_cards

        # Calculate side pots
        side_pots = calculate_side_pots(self.state)
        if not side_pots:
            # Single pot
            side_pots = (SidePot(
                amount=self.state.pot,
                eligible_players=tuple(p.seat for p in active),
            ),)

        players = list(self.state.players)
        results: list[dict] = []
        total_awarded = 0

        for pot in side_pots:
            eligible = [p for p in active if p.seat in pot.eligible_players]
            if not eligible:
                continue

            hole_cards_list = [p.hole_cards for p in eligible]
            winner_indices = compare_hands(hole_cards_list, community)

            share = pot.amount // len(winner_indices)
            remainder = pot.amount % len(winner_indices)

            for i, wi in enumerate(winner_indices):
                winner = eligible[wi]
                award = share + (1 if i < remainder else 0)
                total_awarded += award

                idx = next(j for j, p in enumerate(players) if p.seat == winner.seat)
                players[idx] = replace(players[idx], chips=players[idx].chips + award)

                score = evaluate_nlh_hand(winner.hole_cards, community)
                hand_name = score_to_name(score)

                results.append({
                    "seat": winner.seat,
                    "name": winner.name,
                    "amount": award,
                    "hand": hand_name,
                    "cards": [str(c) for c in winner.hole_cards],
                })

        self.state = replace(self.state, players=tuple(players), pot=0, side_pots=())

        return {
            "winners": results,
            "pot": total_awarded,
            "community": [str(c) for c in community],
            "showdown_hands": [
                {
                    "seat": p.seat,
                    "name": p.name,
                    "cards": [str(c) for c in p.hole_cards],
                    "hand": score_to_name(evaluate_nlh_hand(p.hole_cards, community)),
                }
                for p in active
            ],
        }

    def _advance_dealer(self):
        """Move dealer button to next active player."""
        active_seats = sorted(
            p.seat for p in self.state.players
            if p.chips > 0
        )
        if not active_seats:
            return
        try:
            idx = active_seats.index(self.dealer_seat)
            self.dealer_seat = active_seats[(idx + 1) % len(active_seats)]
        except ValueError:
            self.dealer_seat = active_seats[0]

    def _build_hand_analysis(self) -> list[dict]:
        """Build GTO recommendations based on solver-derived ranges and concepts."""
        if not hasattr(self, '_hand_action_log') or not self._hand_action_log:
            return []

        analysis = []
        for entry in self._hand_action_log:
            action = entry["action"]
            pot = entry["pot"]
            to_call = entry["to_call"]
            street = entry["street"]
            legal = entry["legal_actions"]
            hole_cards = entry.get("hole_cards", ())
            bb = entry.get("big_blind", self.big_blind)
            highest_bet = entry.get("highest_bet", 0)
            player_chips = entry.get("player_chips", 0)
            amount = entry["amount"]

            if street == "preflop":
                result = self._analyze_preflop(
                    hole_cards, action, amount, to_call, pot, legal,
                    bb, highest_bet, player_chips,
                )
            else:
                result = self._analyze_postflop(
                    hole_cards, action, amount, to_call, pot, legal,
                    street, bb, highest_bet, player_chips,
                )

            analysis.append({
                "street": street,
                "your_action": action,
                "amount": amount,
                "gto_recommendation": result["recommendation"],
                "gto_amount": result.get("gto_amount"),
                "reasoning": result["reasoning"],
            })

        return analysis

    def _get_hand_notation(self, hole_cards: tuple[Card, ...]) -> str:
        """Convert hole cards to standard notation like 'AKs', 'TT', 'Q9o'."""
        if len(hole_cards) < 2:
            return "??"
        c1, c2 = hole_cards[0], hole_cards[1]
        from .deck import RANK_SYMBOLS
        r1 = RANK_SYMBOLS[c1.rank]
        r2 = RANK_SYMBOLS[c2.rank]
        if c1.rank == c2.rank:
            return f"{r1}{r2}"
        high, low = (r1, r2) if c1.rank > c2.rank else (r2, r1)
        suffix = "s" if c1.suit == c2.suit else "o"
        return f"{high}{low}{suffix}"

    def _get_human_position(self) -> str:
        """Determine the human's position label for GTO range lookup."""
        if self.state is None:
            return "UTG"
        active = [p for p in self.state.players if p.status != PlayerStatus.SITTING_OUT]
        active_seats = sorted(p.seat for p in active)
        n = len(active_seats)
        dealer = self.dealer_seat
        # Build position list starting from left of dealer
        try:
            d_idx = active_seats.index(dealer)
        except ValueError:
            d_idx = 0

        ordered = []
        for i in range(n):
            ordered.append(active_seats[(d_idx + 1 + i) % n])
        try:
            human_idx = ordered.index(0)
        except ValueError:
            return "UTG"

        if n <= 2:
            return "BTN" if human_idx == 1 else "BB"
        if n == 3:
            labels = ["SB", "BB", "BTN"]
        elif n == 4:
            labels = ["SB", "BB", "UTG", "BTN"]
        elif n == 5:
            labels = ["SB", "BB", "UTG", "CO", "BTN"]
        else:
            labels = ["SB", "BB", "UTG", "MP", "CO", "BTN"]
            if n == 7:
                labels = ["SB", "BB", "UTG", "UTG+1", "MP", "CO", "BTN"]
            elif n == 8:
                labels = ["SB", "BB", "UTG", "UTG+1", "MP", "MP+1", "CO", "BTN"]
            elif n >= 9:
                labels = ["SB", "BB", "UTG", "UTG+1", "UTG+2", "MP", "MP+1", "CO", "BTN"]

        if human_idx < len(labels):
            return labels[human_idx]
        return "MP"

    def _analyze_preflop(
        self, hole_cards: tuple[Card, ...], action: str,
        amount: int, to_call: int, pot: int, legal: list[str],
        bb: int, highest_bet: int, player_chips: int,
    ) -> dict:
        """Analyze a preflop decision against GTO opening/facing ranges."""
        hand = self._get_hand_notation(hole_cards)
        position = self._get_human_position()
        open_size = int(bb * 2.5)

        # --- GTO 6-max preflop open-raise ranges (PokerCoaching charts, 100bb) ---
        rfi_ranges = {
            "UTG": {
                "66+", "A5s", "A9s+",
                "KTs+", "QTs+", "JTs", "T9s", "98s",
                "AQo+",
            },
            "UTG+1": {
                "55+", "A4s+",
                "K9s+", "Q9s+", "J9s+", "T9s", "98s", "87s",
                "AJo+", "KQo",
            },
            "MP": {
                "44+", "A2s+",
                "K9s+", "Q9s+", "J9s+", "T8s+", "98s", "87s", "76s", "65s",
                "ATo+", "KJo+",
            },
            "CO": {
                "22+", "A2s+",
                "K5s+", "Q8s+", "J8s+", "T8s+", "97s+", "86s+", "75s+",
                "64s+", "54s", "43s",
                "A9o+", "KTo+", "QTo+", "JTo",
            },
            "BTN": {
                "22+",
                "A2s+", "K2s+", "Q2s+", "J3s+", "T3s+",
                "95s+", "85s+", "74s+", "64s+", "53s+", "43s",
                "A2o+", "K5o+", "Q8o+", "J8o+", "T7o+", "97o+", "87o",
            },
            "SB": {
                "22+",
                "A2s+", "K2s+", "Q2s+", "J4s+", "T6s+",
                "95s+", "85s+", "74s+", "64s+", "53s+", "43s",
                "A2o+", "K5o+", "Q7o+", "J8o+", "T8o+", "97o+", "87o",
                "76o",
            },
            "BB": set(),
        }

        three_bet_range = {
            "AA", "KK", "QQ", "JJ", "TT",
            "AKs", "AQs", "AJs", "AKo",
            "KQs",
            "A5s", "A4s",
        }

        bb_defend_call = {
            "22+", "A2s+", "K4s+", "Q6s+", "J7s+", "T7s+", "97s+",
            "86s+", "76s", "65s", "54s",
            "A8o+", "K9o+", "QTo+", "JTo",
        }

        in_rfi_range = self._hand_in_range(hand, rfi_ranges.get(position, set()))
        in_3bet_range = self._hand_in_range(hand, three_bet_range)

        # SB open uses 3bb, everyone else 2.5bb
        sb_open = bb * 3
        rfi_amount = sb_open if position == "SB" else open_size

        if to_call == 0:
            if "bet" in legal or "raise" in legal:
                if in_rfi_range:
                    if action == "fold":
                        return {
                            "recommendation": f"raise to {rfi_amount}",
                            "gto_amount": rfi_amount,
                            "reasoning": (
                                f"{hand} is in the GTO open-raise range from {position}. "
                                f"You should raise to {rfi_amount} (2.5x BB). "
                                f"Folding this hand is too tight from {position}."
                            ),
                        }
                    elif action in ("check", "call"):
                        return {
                            "recommendation": f"raise to {rfi_amount}",
                            "gto_amount": rfi_amount,
                            "reasoning": (
                                f"{hand} from {position} should be raised to {rfi_amount}, "
                                f"not limped/checked. GTO preflop: never open-limp. Raise or fold."
                            ),
                        }
                    else:
                        sizing_note = ""
                        if amount > 0:
                            if amount < rfi_amount:
                                sizing_note = (
                                    f" You raised to {amount} — a bit small. "
                                    f"Standard open is {rfi_amount} (2.5x BB)."
                                )
                            elif amount > bb * 4:
                                sizing_note = (
                                    f" You raised to {amount} — larger than standard. "
                                    f"GTO opens to {rfi_amount}. Larger sizes give opponents "
                                    f"better pot odds to fold, reducing your steal equity."
                                )
                            else:
                                sizing_note = f" Good sizing at {amount}."
                        return {
                            "recommendation": f"raise to {rfi_amount}",
                            "gto_amount": rfi_amount,
                            "reasoning": (
                                f"Correct. {hand} is in the {position} open-raise range.{sizing_note}"
                            ),
                        }
                else:
                    if action == "fold":
                        return {
                            "recommendation": "fold",
                            "gto_amount": 0,
                            "reasoning": (
                                f"Correct. {hand} is outside the GTO open-raise range from {position}. "
                                f"Folding saves you chips with a hand that doesn't profit long-term here."
                            ),
                        }
                    else:
                        return {
                            "recommendation": "fold",
                            "gto_amount": 0,
                            "reasoning": (
                                f"{hand} is not in the {position} opening range. "
                                f"GTO says fold. You played {amount} into the pot — "
                                f"this hand loses money from this position long-term."
                            ),
                        }
            else:
                return {
                    "recommendation": "check",
                    "gto_amount": 0,
                    "reasoning": f"No raise to face in the BB. Checking is standard with {hand}.",
                }
        else:
            # Facing a raise
            pot_odds = to_call / (pot + to_call) if (pot + to_call) > 0 else 0
            pot_odds_pct = round(pot_odds * 100)
            # 3-bet sizing: ~3x IP, ~3.5-4x OOP
            is_ip = position in ("BTN", "CO")
            three_bet_multiplier = 3 if is_ip else 3.5
            three_bet_size = int(highest_bet * three_bet_multiplier)
            three_bet_size = min(three_bet_size, player_chips)

            if in_3bet_range:
                if action in ("raise", "bet", "all_in"):
                    sizing_note = ""
                    if amount > 0:
                        if amount < three_bet_size * 0.8:
                            sizing_note = (
                                f" You raised to {amount} — too small. "
                                f"GTO 3-bet is ~{three_bet_size} "
                                f"({'3x' if is_ip else '3.5x'} the open)."
                            )
                        elif amount > three_bet_size * 1.3:
                            sizing_note = (
                                f" You raised to {amount} — on the large side. "
                                f"Standard 3-bet is ~{three_bet_size}. "
                                f"Oversizing narrows your range."
                            )
                        else:
                            sizing_note = f" Good 3-bet sizing at {amount}."
                    return {
                        "recommendation": f"raise to {three_bet_size}",
                        "gto_amount": three_bet_size,
                        "reasoning": (
                            f"{hand} is in the GTO 3-bet range. Raising is correct.{sizing_note}"
                        ),
                    }
                elif action == "call":
                    return {
                        "recommendation": f"raise to {three_bet_size}",
                        "gto_amount": three_bet_size,
                        "reasoning": (
                            f"{hand} should be 3-bet to {three_bet_size}, not flat-called. "
                            f"GTO uses a polarized 3-bet strategy: raise premiums and select "
                            f"bluffs (A5s/A4s), fold or 3-bet the rest. "
                            f"You called {to_call} — that {to_call} should have been a {three_bet_size} raise."
                        ),
                    }
                else:
                    return {
                        "recommendation": f"raise to {three_bet_size}",
                        "gto_amount": three_bet_size,
                        "reasoning": (
                            f"{hand} is strong enough to 3-bet to {three_bet_size}. "
                            f"Folding is a significant mistake — this hand is well within "
                            f"the 3-betting range."
                        ),
                    }

            if position == "BB":
                in_defend = self._hand_in_range(hand, bb_defend_call)
                if in_defend:
                    if action == "call":
                        return {
                            "recommendation": f"call {to_call}",
                            "gto_amount": to_call,
                            "reasoning": (
                                f"Correct. {hand} is in the BB defense range. "
                                f"Calling {to_call} into a pot of {pot} "
                                f"({pot_odds_pct}% pot odds). BB closes the action and "
                                f"gets the best price. GTO defends wide here."
                            ),
                        }
                    elif action == "fold":
                        return {
                            "recommendation": f"call {to_call}",
                            "gto_amount": to_call,
                            "reasoning": (
                                f"{hand} should defend from the BB. Call {to_call} into "
                                f"a pot of {pot} ({pot_odds_pct}% pot odds). "
                                f"You're closing the action — folding is too tight."
                            ),
                        }

            if action == "fold":
                return {
                    "recommendation": "fold",
                    "gto_amount": 0,
                    "reasoning": (
                        f"Correct. {hand} from {position} facing a raise to {highest_bet}. "
                        f"Not in your 3-bet range and cold-calling is exploitable. "
                        f"Saving the {to_call} call is the right play."
                    ),
                }
            elif action == "call":
                return {
                    "recommendation": "fold (or 3-bet)",
                    "gto_amount": 0,
                    "reasoning": (
                        f"{hand} from {position}: GTO prefers 3-bet or fold vs a raise "
                        f"(except from BB). You called {to_call} — cold-calling is exploitable. "
                        f"Either 3-bet to {three_bet_size} with a stronger hand, or fold."
                    ),
                }
            else:
                return {
                    "recommendation": action,
                    "gto_amount": amount,
                    "reasoning": f"Non-standard action with {hand} from {position}.",
                }

    def _analyze_postflop(
        self, hole_cards: tuple[Card, ...], action: str,
        amount: int, to_call: int, pot: int, legal: list[str],
        street: str, bb: int, highest_bet: int, player_chips: int,
    ) -> dict:
        """Analyze a postflop decision using GTO c-bet/defense concepts."""
        hand = self._get_hand_notation(hole_cards)
        community = self.state.community_cards if self.state else ()

        if hole_cards and community:
            score = evaluate_nlh_hand(hole_cards, community)
            category = score[0]  # 0=high card ... 8=straight flush
            hand_name = score_to_name(score)
        else:
            category = 0
            hand_name = "unknown"

        # Pre-compute GTO bet sizes
        small_bet = max(bb, int(pot * 0.33))        # 33% pot (dry boards, small c-bet)
        medium_bet = max(bb, int(pot * 0.66))       # 66% pot (standard value/bluff)
        large_bet = max(bb, int(pot * 0.75))        # 75% pot (strong value, wet boards)
        overbet = max(bb, int(pot * 1.3))           # 130% pot (nutted hands)

        # Actual bet as % of pot
        bet_pct = round((amount / pot) * 100) if pot > 0 and amount > 0 else 0

        if to_call == 0:
            # We can check or bet
            if action == "fold":
                return {
                    "recommendation": "check (0)",
                    "gto_amount": 0,
                    "reasoning": (
                        f"You can check for free — never fold when checking is an option. "
                        f"This is always a mistake. You gave up {amount if amount else 'nothing'} "
                        f"when you could have checked for 0."
                    ),
                }

            if category >= 4:  # Straight or better
                gto_bet = large_bet
                if action == "check":
                    return {
                        "recommendation": f"bet {gto_bet}",
                        "gto_amount": gto_bet,
                        "reasoning": (
                            f"You have {hand_name}. GTO bets for value here — "
                            f"bet {gto_bet} (75% of the {pot} pot). Strong made hands "
                            f"need to build the pot and charge draws."
                        ),
                    }
                else:
                    sizing_note = ""
                    if bet_pct < 33:
                        sizing_note = (
                            f"You bet {amount} ({bet_pct}% pot) — too small. "
                            f"Bet {gto_bet} (75% pot) to charge draws and build the pot."
                        )
                    elif bet_pct > 110:
                        sizing_note = (
                            f"You bet {amount} ({bet_pct}% pot) — an overbet. "
                            f"This can work with the nuts (overbets to ~{overbet}), "
                            f"but standard value is {gto_bet} (75% pot)."
                        )
                    else:
                        sizing_note = (
                            f"You bet {amount} ({bet_pct}% pot). "
                            f"Good — GTO targets around {gto_bet} (75% pot) with strong value."
                        )
                    return {
                        "recommendation": f"bet {gto_bet}",
                        "gto_amount": gto_bet,
                        "reasoning": f"Correct to bet with {hand_name}. {sizing_note}",
                    }

            elif category >= 2:  # Two pair or trips
                gto_bet = medium_bet
                if action == "bet":
                    sizing_note = ""
                    if bet_pct < 25:
                        sizing_note = (
                            f"You bet {amount} ({bet_pct}% pot) — too small. "
                            f"If betting, size it to {gto_bet} (66% pot)."
                        )
                    elif bet_pct > 90:
                        sizing_note = (
                            f"You bet {amount} ({bet_pct}% pot) — a bit large for "
                            f"a medium hand. {gto_bet} (66% pot) is more standard."
                        )
                    else:
                        sizing_note = (
                            f"You bet {amount} ({bet_pct}% pot). "
                            f"Good sizing — GTO targets around {gto_bet} (66% pot)."
                        )
                    return {
                        "recommendation": f"bet {gto_bet} or check",
                        "gto_amount": gto_bet,
                        "reasoning": (
                            f"{hand_name}: GTO mixes betting and checking. "
                            f"{sizing_note} Checking to trap is also valid."
                        ),
                    }
                else:
                    return {
                        "recommendation": f"check or bet {gto_bet}",
                        "gto_amount": 0,
                        "reasoning": (
                            f"{hand_name}: checking is fine for pot-control or trapping. "
                            f"If betting, size to {gto_bet} (66% of {pot} pot). "
                            f"GTO checks this strength ~40-50% of the time."
                        ),
                    }

            elif category == 1:  # One pair
                if action == "bet":
                    return {
                        "recommendation": f"check (0)",
                        "gto_amount": 0,
                        "reasoning": (
                            f"{hand_name} is marginal. You bet {amount} ({bet_pct}% pot) — "
                            f"GTO usually checks one-pair hands for pot control. "
                            f"Betting {amount} turns this into a bluff since better hands call "
                            f"and worse hands fold. Check and see a free card instead."
                        ),
                    }
                else:
                    return {
                        "recommendation": "check (0)",
                        "gto_amount": 0,
                        "reasoning": (
                            f"Good. {hand_name} — checking saves you from bloating the pot "
                            f"with a marginal holding. Pot-control lets you reach showdown cheaply."
                        ),
                    }

            else:  # High card
                bluff_bet = small_bet
                if action == "bet":
                    return {
                        "recommendation": f"check or bet {bluff_bet} (bluff)",
                        "gto_amount": 0,
                        "reasoning": (
                            f"{hand_name} — no showdown value. You bet {amount} ({bet_pct}% pot). "
                            f"As a bluff, GTO uses small sizing: {bluff_bet} (33% pot) on dry boards, "
                            f"{medium_bet} (66% pot) on wet boards. "
                            f"Only bluff with hands that have draw equity."
                        ),
                    }
                else:
                    return {
                        "recommendation": "check (0)",
                        "gto_amount": 0,
                        "reasoning": (
                            f"{hand_name} — weak hand. Checking to see a free card is correct. "
                            f"If you had a draw, a bluff bet of {bluff_bet} (33% pot) could work."
                        ),
                    }
        else:
            # Facing a bet
            pot_odds = to_call / (pot + to_call) if (pot + to_call) > 0 else 0
            pot_odds_pct = round(pot_odds * 100)
            mdf = pot / (pot + to_call) if (pot + to_call) > 0 else 0.5
            mdf_pct = round(mdf * 100)
            # Raise sizing: ~2.5-3x the bet
            raise_size = min(int(highest_bet * 2.75), player_chips)

            if action == "fold":
                if category >= 3:
                    return {
                        "recommendation": f"call {to_call} or raise to {raise_size}",
                        "gto_amount": to_call,
                        "reasoning": (
                            f"Folding {hand_name} is too tight. Call {to_call} — you need "
                            f"{pot_odds_pct}% equity and {hand_name} has plenty. "
                            f"With {hand_name}, you could even raise to {raise_size} for value. "
                            f"MDF: defend {mdf_pct}% of your range vs this bet."
                        ),
                    }
                elif category >= 1:
                    return {
                        "recommendation": f"call {to_call} or fold",
                        "gto_amount": to_call,
                        "reasoning": (
                            f"{hand_name}: need {pot_odds_pct}% equity to call {to_call} "
                            f"into a pot of {pot}. MDF says defend {mdf_pct}% of range. "
                            f"Folding can be correct vs large bets with weak pairs, "
                            f"but consider if you have draw equity too."
                        ),
                    }
                else:
                    return {
                        "recommendation": "fold (0)",
                        "gto_amount": 0,
                        "reasoning": (
                            f"Correct fold. {hand_name} — you'd need {pot_odds_pct}% equity to call "
                            f"{to_call} and don't have it. Saving {to_call} is the right play."
                        ),
                    }

            elif action == "call":
                if category >= 3:
                    return {
                        "recommendation": f"call {to_call} or raise to {raise_size}",
                        "gto_amount": to_call,
                        "reasoning": (
                            f"Calling {to_call} with {hand_name} is fine. You could also raise "
                            f"to {raise_size} for value — GTO raises the top of its range "
                            f"some % of the time to stay balanced."
                        ),
                    }
                elif category >= 1:
                    return {
                        "recommendation": f"call {to_call}",
                        "gto_amount": to_call,
                        "reasoning": (
                            f"Calling {to_call} with {hand_name}. Pot odds: {pot_odds_pct}%, "
                            f"MDF: {mdf_pct}%. Standard call with a middle-of-range hand."
                        ),
                    }
                else:
                    return {
                        "recommendation": "fold (0)",
                        "gto_amount": 0,
                        "reasoning": (
                            f"Calling {to_call} with {hand_name} and no draw is a mistake. "
                            f"You spent {to_call} with only {pot_odds_pct}% pot odds and likely "
                            f"not enough equity. Fold and save the {to_call}."
                        ),
                    }

            elif action in ("raise", "bet", "all_in"):
                if category >= 4:
                    sizing_note = ""
                    if amount < raise_size * 0.7:
                        sizing_note = (
                            f"You raised to {amount} — small. GTO raise is ~{raise_size} "
                            f"(~2.75x the bet) to maximize value."
                        )
                    elif amount > raise_size * 1.5:
                        sizing_note = (
                            f"You raised to {amount} — very large. Standard is ~{raise_size}. "
                            f"Big raises fold out medium hands you want calling."
                        )
                    else:
                        sizing_note = f"Good raise sizing at {amount} (target: ~{raise_size})."
                    return {
                        "recommendation": f"raise to {raise_size}",
                        "gto_amount": raise_size,
                        "reasoning": (
                            f"Raising with {hand_name} for value. {sizing_note} "
                            f"GTO raises nutted hands and mixes in some bluffs."
                        ),
                    }
                elif category <= 1:
                    return {
                        "recommendation": f"fold (0) or raise to {raise_size} (bluff)",
                        "gto_amount": 0,
                        "reasoning": (
                            f"You raised to {amount} with {hand_name} — this is a bluff. "
                            f"GTO does bluff-raise sometimes, but the default with weak hands "
                            f"is fold. If bluffing, size to {raise_size} (~2.75x the bet). "
                            f"Only bluff-raise with blocker/draw equity."
                        ),
                    }
                else:
                    return {
                        "recommendation": f"call {to_call}",
                        "gto_amount": to_call,
                        "reasoning": (
                            f"You raised to {amount} with {hand_name} — medium hands are "
                            f"typically calls, not raises. You spent {amount} when calling "
                            f"{to_call} would have been enough. Raising turns this into a bluff "
                            f"since only better hands continue."
                        ),
                    }

            return {
                "recommendation": action,
                "gto_amount": amount,
                "reasoning": f"{hand_name} on {street}. Pot odds: {pot_odds_pct}%.",
            }

    @staticmethod
    def _hand_in_range(hand: str, range_set: set[str]) -> bool:
        """Check if a hand notation is within a GTO range set.

        Handles notations like 'AKs', 'TT', 'Q9o' and range shorthand
        like '66+', 'A9s+', 'KTo+'.
        """
        if hand in range_set:
            return True

        # Parse hand
        if len(hand) == 2:
            # Pocket pair like 'TT'
            r = hand[0]
        elif len(hand) == 3:
            h, l, s = hand[0], hand[1], hand[2]
        else:
            return False

        rank_order = "23456789TJQKA"

        def rank_val(c: str) -> int:
            return rank_order.index(c) if c in rank_order else -1

        for entry in range_set:
            if entry == hand:
                return True

            # Handle '+' ranges
            if entry.endswith("+"):
                base = entry[:-1]
                if len(base) == 2 and base[0] == base[1]:
                    # Pair+ like '66+'
                    if len(hand) == 2 and hand[0] == hand[1]:
                        if rank_val(hand[0]) >= rank_val(base[0]):
                            return True
                elif len(base) == 3 and len(hand) == 3:
                    # Suited/offsuit+ like 'A9s+', 'KTo+'
                    if hand[2] != base[2]:
                        continue
                    # Same high card, low card >= base low card
                    if hand[0] == base[0] and rank_val(hand[1]) >= rank_val(base[1]):
                        return True

        return False

    def get_state(self) -> GameState | None:
        return self.state


class BasicBot:
    """Bot using solver-derived GTO ranges with configurable play style.

    Styles:
      - "gto"        Pure GTO. Strict range adherence, standard sizing, no deviations.
      - "mixed"      GTO backbone + exploitative elements: wider opens, traps,
                     semi-bluffs, varied sizing. (default)
      - "aggressive"  Wider ranges, more 3-bets/bluffs, larger sizing.
      - "passive"     Tighter ranges, more calling, less raising.
    """

    # ----------------------------------------------------------------
    # GTO 6-max RFI ranges (PokerCoaching / solver-derived, 100bb)
    # ----------------------------------------------------------------
    RFI_RANGES: dict[str, set[str]] = {
        "UTG": {
            "66+",
            "A5s", "A9s+",
            "KTs+", "QTs+", "JTs", "T9s", "98s",
            "AQo+",
        },
        "UTG+1": {
            "55+",
            "A4s+",
            "K9s+", "Q9s+", "J9s+", "T9s", "98s", "87s",
            "AJo+", "KQo",
        },
        "MP": {
            "44+",
            "A2s+",
            "K9s+", "Q9s+", "J9s+", "T8s+", "98s", "87s", "76s", "65s",
            "ATo+", "KJo+",
        },
        "CO": {
            "22+",
            "A2s+",
            "K5s+", "Q8s+", "J8s+", "T8s+", "97s+", "86s+", "75s+",
            "64s+", "54s", "43s",
            "A9o+", "KTo+", "QTo+", "JTo",
        },
        "BTN": {
            # ~55% — PokerCoaching implementable chart
            "22+",
            "A2s+", "K2s+", "Q2s+", "J3s+", "T3s+",
            "95s+", "85s+", "74s+", "64s+", "53s+", "43s",
            "A2o+", "K5o+", "Q8o+", "J8o+", "T7o+", "97o+", "87o",
        },
        "SB": {
            # ~46% — 3bb open
            "22+",
            "A2s+", "K2s+", "Q2s+", "J4s+", "T6s+",
            "95s+", "85s+", "74s+", "64s+", "53s+", "43s",
            "A2o+", "K5o+", "Q7o+", "J8o+", "T8o+", "97o+", "87o", "76o",
        },
        "BB": set(),
    }

    # ----------------------------------------------------------------
    # 3-bet ranges (value + bluff)
    # ----------------------------------------------------------------
    THREE_BET_RANGE: set[str] = {
        # Value
        "AA", "KK", "QQ", "JJ", "TT",
        "AKs", "AQs", "AJs", "AKo",
        "KQs",
        # Bluffs (blocker aces)
        "A5s", "A4s",
    }

    # ----------------------------------------------------------------
    # Flat-call vs raise from in-position spots (BTN, CO)
    # ----------------------------------------------------------------
    FLAT_CALL_IP: set[str] = {
        "22", "33", "44", "55", "66", "77", "88", "99",
        "ATs", "A9s", "A8s", "A7s", "A6s", "A5s", "A4s", "A3s", "A2s",
        "KQs", "KJs", "KTs", "QJs", "QTs", "JTs", "T9s", "98s", "87s",
        "76s", "65s", "54s",
        "AQo", "AJo", "ATo", "KQo",
    }

    # ----------------------------------------------------------------
    # Flat-call vs raise from out-of-position spots (UTG+1, MP, HJ)
    # ----------------------------------------------------------------
    FLAT_CALL_OOP: set[str] = {
        "22", "33", "44", "55", "66", "77", "88", "99",
        "ATs", "A9s",
        "KQs", "KJs", "QJs", "JTs", "T9s", "98s",
        "AQo", "AJo",
    }

    # ----------------------------------------------------------------
    # SB flat-call vs raise (tighter — SB mostly 3-bets or folds)
    # ----------------------------------------------------------------
    SB_FLAT_CALL: set[str] = {
        "22", "33", "44", "55", "66", "77", "88", "99",
        "ATs", "A9s", "A8s",
        "KQs", "KJs", "KTs", "QJs", "QTs", "JTs", "T9s", "98s",
        "87s", "76s",
        "AQo", "AJo",
    }

    # ----------------------------------------------------------------
    # BB defence (call) vs single raise
    # ----------------------------------------------------------------
    BB_DEFEND_CALL: set[str] = {
        "22+",
        "A2s+", "K4s+", "Q6s+", "J7s+", "T7s+", "97s+",
        "86s+", "76s", "65s", "54s",
        "A8o+", "K9o+", "QTo+", "JTo",
    }

    # ----------------------------------------------------------------
    # Facing a 3-bet after RFI
    # ----------------------------------------------------------------
    FOUR_BET_RANGE: set[str] = {"AA", "KK", "QQ", "AKs", "AKo"}
    CALL_VS_3BET: set[str] = {
        "JJ", "TT", "99",
        "AQs", "AJs", "ATs", "KQs",
        "AQo",
    }

    def __init__(self, style: str = "mixed"):
        self.style = style

    # ================================================================
    #  PUBLIC API
    # ================================================================

    async def get_action(
        self, state: GameState, legal_actions: list[LegalAction], seat: int
    ) -> Action:
        """Choose an action using GTO ranges, adjusted by play style."""
        player = state.get_player(seat)
        if player is None:
            return Action(ActionType.FOLD, player_idx=seat)

        if not state.community_cards:
            return self._preflop_action(state, legal_actions, seat, player)
        return self._postflop_action(state, legal_actions, seat, player)

    # ================================================================
    #  PREFLOP
    # ================================================================

    def _preflop_action(
        self, state: GameState, legal_actions: list[LegalAction],
        seat: int, player: PlayerState,
    ) -> Action:
        position = self._get_position(state, seat)
        hand = self._get_hand_notation(player.hole_cards)
        bb = state.big_blind

        highest_bet = max(p.current_bet for p in state.players)
        to_call = highest_bet - player.current_bet
        can_check = any(la.type == ActionType.CHECK for la in legal_actions)

        in_rfi = self._hand_in_range(hand, self.RFI_RANGES.get(position, set()))
        in_3bet = self._hand_in_range(hand, self.THREE_BET_RANGE)
        in_flat_ip = self._hand_in_range(hand, self.FLAT_CALL_IP)
        in_flat_oop = self._hand_in_range(hand, self.FLAT_CALL_OOP)
        in_sb_flat = self._hand_in_range(hand, self.SB_FLAT_CALL)
        in_bb_defend = self._hand_in_range(hand, self.BB_DEFEND_CALL)
        in_4bet = self._hand_in_range(hand, self.FOUR_BET_RANGE)
        in_call_3bet = self._hand_in_range(hand, self.CALL_VS_3BET)

        # Style-based range loosening
        extra_open = self._style_extra_open(hand, position)

        # ---- No raise to face (unopened pot or BB option) ----
        if to_call <= 0 or (to_call <= bb and can_check is False and to_call == bb):
            # Check for limped pot — BB option to check
            if can_check and to_call <= 0:
                if in_rfi:
                    # BB with a raising hand — raise for value
                    raise_la = self._find(legal_actions, ActionType.RAISE)
                    if raise_la:
                        open_size = int(bb * 3)
                        amount = max(raise_la.min_amount, min(open_size, raise_la.max_amount))
                        return Action(ActionType.RAISE, amount, seat)
                return Action(ActionType.CHECK, 0, seat)

            # Open-raise spot
            if in_rfi or extra_open:
                raise_la = self._find(legal_actions, ActionType.RAISE)
                bet_la = self._find(legal_actions, ActionType.BET)
                action_la = raise_la or bet_la
                if action_la:
                    open_size = self._open_size(bb, position)
                    amount = max(action_la.min_amount, min(open_size, action_la.max_amount))
                    return Action(action_la.type, amount, seat)

            # Not in open range — check if possible, else fold
            if can_check:
                return Action(ActionType.CHECK, 0, seat)
            return self._fold_or_check(legal_actions, seat)

        # ---- Facing a raise ----
        is_ip = position in ("BTN", "CO")

        # Detect if we are facing a 3-bet (we already put money in via RFI)
        facing_3bet = player.current_bet > bb and to_call > 0

        if facing_3bet:
            # Facing 3-bet after our RFI
            if in_4bet:
                raise_la = self._find(legal_actions, ActionType.RAISE)
                if raise_la:
                    four_bet = int(highest_bet * 2.5)
                    amount = max(raise_la.min_amount, min(four_bet, raise_la.max_amount))
                    return Action(ActionType.RAISE, amount, seat)
                call_la = self._find_call(legal_actions)
                if call_la:
                    return Action(call_la.type, call_la.min_amount, seat)
            if in_call_3bet:
                call_la = self._find_call(legal_actions)
                if call_la:
                    return Action(call_la.type, call_la.min_amount, seat)
            return self._fold_or_check(legal_actions, seat)

        # 3-bet with premium range
        if in_3bet:
            raise_la = self._find(legal_actions, ActionType.RAISE)
            if raise_la:
                multiplier = 3.0 if is_ip else 3.5
                three_bet = int(highest_bet * multiplier)
                amount = max(raise_la.min_amount, min(three_bet, raise_la.max_amount))
                return Action(ActionType.RAISE, amount, seat)
            call_la = self._find_call(legal_actions)
            if call_la:
                return Action(call_la.type, call_la.min_amount, seat)

        # Mixed/aggressive: sometimes light 3-bet with suited connectors
        if self.style in ("mixed", "aggressive") and self._should_light_3bet(hand):
            raise_la = self._find(legal_actions, ActionType.RAISE)
            if raise_la:
                three_bet = int(highest_bet * (3.0 if is_ip else 3.5))
                amount = max(raise_la.min_amount, min(three_bet, raise_la.max_amount))
                return Action(ActionType.RAISE, amount, seat)

        # Flat-call with position-appropriate ranges
        should_flat = False
        if is_ip and in_flat_ip:
            should_flat = True
        elif position == "SB" and in_sb_flat:
            should_flat = True
        elif position not in ("BB", "SB", "BTN", "CO") and in_flat_oop:
            should_flat = True

        if should_flat:
            call_la = self._find_call(legal_actions)
            if call_la:
                return Action(call_la.type, call_la.min_amount, seat)

        # BB defence
        if position == "BB" and in_bb_defend:
            call_la = self._find_call(legal_actions)
            if call_la:
                return Action(call_la.type, call_la.min_amount, seat)

        # Not in any continuing range — fold
        return self._fold_or_check(legal_actions, seat)

    # ================================================================
    #  POSTFLOP
    # ================================================================

    def _postflop_action(
        self, state: GameState, legal_actions: list[LegalAction],
        seat: int, player: PlayerState,
    ) -> Action:
        score = evaluate_nlh_hand(player.hole_cards, state.community_cards)
        category = score[0]  # 0=high card … 8=straight flush

        can_check = any(la.type == ActionType.CHECK for la in legal_actions)
        highest_bet = max(p.current_bet for p in state.players)
        to_call = highest_bet - player.current_bet
        pot = state.pot
        bb = state.big_blind

        if can_check:
            return self._postflop_check_or_bet(
                state, legal_actions, seat, category, pot, bb,
            )
        return self._postflop_facing_bet(
            state, legal_actions, seat, category, pot, bb,
            to_call, highest_bet, player,
        )

    def _postflop_check_or_bet(
        self, state: GameState, legal_actions: list[LegalAction],
        seat: int, category: int, pot: int, bb: int,
    ) -> Action:
        """No bet to face — decide whether to check or bet."""
        bet_la = self._find(legal_actions, ActionType.BET)

        # --- Style multipliers ---
        if self.style == "gto":
            bet_strong, bet_medium, bet_weak, bluff = 0.85, 0.50, 0.0, 0.0
        elif self.style == "aggressive":
            bet_strong, bet_medium, bet_weak, bluff = 0.95, 0.70, 0.30, 0.35
        elif self.style == "passive":
            bet_strong, bet_medium, bet_weak, bluff = 0.60, 0.30, 0.05, 0.05
        else:  # mixed
            bet_strong, bet_medium, bet_weak, bluff = 0.85, 0.50, 0.15, 0.20

        if category >= 4:  # Straight or better — value bet
            # Mixed/passive: occasionally slowplay the nuts
            if self.style in ("mixed", "passive") and category >= 6 and random.random() < 0.25:
                return Action(ActionType.CHECK, 0, seat)
            if bet_la and random.random() < bet_strong:
                size = self._bet_size(pot, "value")
                amount = self._clamp(size, bet_la, bb)
                return Action(ActionType.BET, amount, seat)

        elif category >= 2:  # Two pair / trips
            if bet_la and random.random() < bet_medium:
                size = self._bet_size(pot, "medium")
                amount = self._clamp(size, bet_la, bb)
                return Action(ActionType.BET, amount, seat)

        elif category == 1:  # One pair — pot control
            if bet_la and random.random() < bet_weak:
                size = self._bet_size(pot, "small")
                amount = self._clamp(size, bet_la, bb)
                return Action(ActionType.BET, amount, seat)

        else:  # High card — bluff
            if bet_la and random.random() < bluff:
                size = self._bet_size(pot, "bluff")
                amount = self._clamp(size, bet_la, bb)
                return Action(ActionType.BET, amount, seat)

        return Action(ActionType.CHECK, 0, seat)

    def _postflop_facing_bet(
        self, state: GameState, legal_actions: list[LegalAction],
        seat: int, category: int, pot: int, bb: int,
        to_call: int, highest_bet: int, player: PlayerState,
    ) -> Action:
        """Facing a bet — decide fold / call / raise."""
        mdf = pot / (pot + to_call) if (pot + to_call) > 0 else 0.5

        # --- Style adjustments ---
        if self.style == "aggressive":
            raise_freq_strong = 0.65
            raise_freq_medium = 0.30
            call_mdf_mult = 0.85
            bluff_raise = 0.15
        elif self.style == "passive":
            raise_freq_strong = 0.30
            raise_freq_medium = 0.08
            call_mdf_mult = 0.90
            bluff_raise = 0.02
        elif self.style == "gto":
            raise_freq_strong = 0.55
            raise_freq_medium = 0.20
            call_mdf_mult = 0.75
            bluff_raise = 0.08
        else:  # mixed
            raise_freq_strong = 0.55
            raise_freq_medium = 0.20
            call_mdf_mult = 0.75
            bluff_raise = 0.10

        if category >= 4:  # Straight+ — raise for value or call
            raise_la = self._find(legal_actions, ActionType.RAISE)
            if raise_la and random.random() < raise_freq_strong:
                amount = self._clamp(int(highest_bet * 2.75), raise_la, bb)
                return Action(ActionType.RAISE, amount, seat)
            call_la = self._find_call(legal_actions)
            if call_la:
                return Action(call_la.type, call_la.min_amount, seat)

        elif category >= 2:  # Two pair / trips
            raise_la = self._find(legal_actions, ActionType.RAISE)
            if raise_la and random.random() < raise_freq_medium:
                amount = self._clamp(int(highest_bet * 2.75), raise_la, bb)
                return Action(ActionType.RAISE, amount, seat)
            call_la = self._find_call(legal_actions)
            if call_la:
                return Action(call_la.type, call_la.min_amount, seat)

        elif category == 1:  # One pair — defend per MDF
            if random.random() < mdf * call_mdf_mult:
                call_la = self._find_call(legal_actions)
                if call_la:
                    return Action(call_la.type, call_la.min_amount, seat)

        else:  # High card — bluff-raise rarely
            raise_la = self._find(legal_actions, ActionType.RAISE)
            if raise_la and random.random() < bluff_raise:
                amount = self._clamp(int(highest_bet * 2.75), raise_la, bb)
                return Action(ActionType.RAISE, amount, seat)

        # Default: fold (or check if available — shouldn't be here but safety)
        return self._fold_or_check(legal_actions, seat)

    # ================================================================
    #  STYLE HELPERS
    # ================================================================

    def _style_extra_open(self, hand: str, position: str) -> bool:
        """In non-GTO styles, sometimes open outside strict RFI range."""
        if self.style == "gto":
            return False
        if self.style == "aggressive":
            # Open ~10% extra hands from LP
            if position in ("BTN", "CO", "SB") and random.random() < 0.12:
                return True
            if random.random() < 0.05:
                return True
        elif self.style == "mixed":
            if position in ("BTN", "CO") and random.random() < 0.06:
                return True
        return False

    def _should_light_3bet(self, hand: str) -> bool:
        """Decide whether to make a light 3-bet with a non-premium hand."""
        light_3bet_candidates = {
            "T9s", "98s", "87s", "76s", "65s", "54s",
            "K9s", "Q9s", "J9s",
            "A3s", "A2s",
        }
        if self.style == "aggressive":
            freq = 0.18
        elif self.style == "mixed":
            freq = 0.08
        else:
            return False
        return hand in light_3bet_candidates and random.random() < freq

    def _open_size(self, bb: int, position: str) -> int:
        """Determine open-raise sizing."""
        base = bb * 3 if position == "SB" else int(bb * 2.5)
        if self.style == "aggressive":
            # Vary sizing 2.5-3.5x
            base = int(bb * (2.5 + random.random()))
        elif self.style == "mixed":
            # Slight variation
            base = int(bb * (2.3 + random.random() * 0.4))
        return base

    def _bet_size(self, pot: int, category: str) -> int:
        """Choose a bet size based on hand category and style."""
        if self.style == "gto":
            sizes = {"value": 0.75, "medium": 0.66, "small": 0.33, "bluff": 0.33}
        elif self.style == "aggressive":
            sizes = {"value": 0.85, "medium": 0.75, "small": 0.50, "bluff": 0.40}
        elif self.style == "passive":
            sizes = {"value": 0.55, "medium": 0.40, "small": 0.25, "bluff": 0.25}
        else:  # mixed
            # Add small random noise for unpredictability
            noise = (random.random() - 0.5) * 0.1
            sizes = {
                "value": 0.75 + noise,
                "medium": 0.66 + noise,
                "small": 0.33 + noise,
                "bluff": 0.33 + noise,
            }
        return max(1, int(pot * sizes.get(category, 0.5)))

    # ================================================================
    #  STATIC HELPERS
    # ================================================================

    @staticmethod
    def _find(actions: list[LegalAction], t: ActionType) -> LegalAction | None:
        return next((la for la in actions if la.type == t), None)

    @staticmethod
    def _find_call(actions: list[LegalAction]) -> LegalAction | None:
        return next(
            (la for la in actions if la.type in (ActionType.CALL, ActionType.ALL_IN)),
            None,
        )

    @staticmethod
    def _fold_or_check(actions: list[LegalAction], seat: int) -> Action:
        for la in actions:
            if la.type == ActionType.CHECK:
                return Action(ActionType.CHECK, 0, seat)
        for la in actions:
            if la.type == ActionType.FOLD:
                return Action(ActionType.FOLD, 0, seat)
        return Action(ActionType.FOLD, 0, seat)

    @staticmethod
    def _clamp(amount: int, la: LegalAction, bb: int) -> int:
        return max(la.min_amount, min(max(bb, amount), la.max_amount))

    @staticmethod
    def _get_position(state: GameState, seat: int) -> str:
        """Determine position label for any seat."""
        active = [p for p in state.players if p.status != PlayerStatus.SITTING_OUT]
        active_seats = sorted(p.seat for p in active)
        n = len(active_seats)
        dealer = state.dealer_seat

        try:
            d_idx = active_seats.index(dealer)
        except ValueError:
            d_idx = 0

        ordered = [active_seats[(d_idx + 1 + i) % n] for i in range(n)]

        try:
            seat_idx = ordered.index(seat)
        except ValueError:
            return "UTG"

        if n <= 2:
            return "BTN" if seat_idx == 1 else "BB"
        if n == 3:
            labels = ["SB", "BB", "BTN"]
        elif n == 4:
            labels = ["SB", "BB", "UTG", "BTN"]
        elif n == 5:
            labels = ["SB", "BB", "UTG", "CO", "BTN"]
        elif n == 6:
            labels = ["SB", "BB", "UTG", "MP", "CO", "BTN"]
        elif n == 7:
            labels = ["SB", "BB", "UTG", "UTG+1", "MP", "CO", "BTN"]
        elif n == 8:
            labels = ["SB", "BB", "UTG", "UTG+1", "MP", "MP+1", "CO", "BTN"]
        else:
            labels = ["SB", "BB", "UTG", "UTG+1", "UTG+2", "MP", "MP+1", "CO", "BTN"]

        return labels[seat_idx] if seat_idx < len(labels) else "MP"

    @staticmethod
    def _get_hand_notation(hole_cards: tuple[Card, ...]) -> str:
        """Convert hole cards to standard notation like 'AKs', 'TT', 'Q9o'."""
        if len(hole_cards) < 2:
            return "??"
        c1, c2 = hole_cards[0], hole_cards[1]
        from .deck import RANK_SYMBOLS
        r1 = RANK_SYMBOLS[c1.rank]
        r2 = RANK_SYMBOLS[c2.rank]
        if c1.rank == c2.rank:
            return f"{r1}{r2}"
        high, low = (r1, r2) if c1.rank > c2.rank else (r2, r1)
        suffix = "s" if c1.suit == c2.suit else "o"
        return f"{high}{low}{suffix}"

    @staticmethod
    def _hand_in_range(hand: str, range_set: set[str]) -> bool:
        """Check if a hand notation is within a GTO range set."""
        if hand in range_set:
            return True

        rank_order = "23456789TJQKA"

        def rank_val(c: str) -> int:
            return rank_order.index(c) if c in rank_order else -1

        for entry in range_set:
            if entry == hand:
                return True
            if entry.endswith("+"):
                base = entry[:-1]
                if len(base) == 2 and base[0] == base[1]:
                    if len(hand) == 2 and hand[0] == hand[1]:
                        if rank_val(hand[0]) >= rank_val(base[0]):
                            return True
                elif len(base) == 3 and len(hand) == 3:
                    if hand[2] != base[2]:
                        continue
                    if hand[0] == base[0] and rank_val(hand[1]) >= rank_val(base[1]):
                        return True

        return False
