"""WebSocket handler for real-time poker gameplay."""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

from ..engine.action import Action, ActionType, LegalAction
from ..engine.betting import get_legal_actions
from ..engine.game_manager import BasicBot, GameManager
from ..engine.game_state import GameState


ACTION_TYPE_MAP = {
    "fold": ActionType.FOLD,
    "check": ActionType.CHECK,
    "call": ActionType.CALL,
    "bet": ActionType.BET,
    "raise": ActionType.RAISE,
    "all_in": ActionType.ALL_IN,
}

BOT_NAMES = [
    "Alice", "Bob", "Charlie", "Diana", "Eve",
    "Frank", "Grace", "Hank",
]


class GameSession:
    """Manages a single poker game session with WebSocket communication."""

    def __init__(self, game_id: str, config: dict):
        self.game_id = game_id
        self.config = config
        self.websocket: WebSocket | None = None
        self.manager: GameManager | None = None
        self.bot = BasicBot(style=config.get("bot_style", "mixed"))
        self._human_action_future: asyncio.Future | None = None
        self._next_hand_future: asyncio.Future | None = None
        self._running = False

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.websocket = websocket
        self._setup_game()

    def _setup_game(self):
        variant = self.config.get("variant", "nlh")
        small_blind = self.config.get("small_blind", 1)
        big_blind = self.config.get("big_blind", 2)
        buy_in = self.config.get("buy_in", 200)
        game_mode = self.config.get("game_mode", "cash")
        num_players = self.config.get("num_players", 6)
        player_name = self.config.get("player_name", "Player")

        self.manager = GameManager(
            variant=variant,
            small_blind=small_blind,
            big_blind=big_blind,
            buy_in=buy_in,
            game_mode=game_mode,
        )

        # Set up player configs
        player_configs = [
            {"name": player_name, "seat": 0, "is_human": True, "chips": buy_in}
        ]
        for i in range(1, num_players):
            player_configs.append({
                "name": BOT_NAMES[i - 1] if i - 1 < len(BOT_NAMES) else f"Bot {i}",
                "seat": i,
                "is_human": False,
                "chips": buy_in,
            })

        self.manager.add_players(player_configs)
        self.manager.set_callbacks(
            get_human_action=self._get_human_action,
            get_bot_action=self._get_bot_action,
            emit_event=self._emit_event,
        )

    async def _emit_event(self, event_type: str, data: dict):
        """Send event to the connected WebSocket client."""
        if self.websocket:
            if event_type == "showdown":
                # Use revealed state (all cards visible) for showdown
                if "revealed_state" in data:
                    data["state"] = data.pop("revealed_state")
                elif self.manager and self.manager.state:
                    data["state"] = self.manager.state.to_dict(viewer_seat=-1)
            elif "state" not in data and self.manager and self.manager.state:
                # Normal events: mask cards for viewer at seat 0
                data["state"] = self.manager.state.to_dict(viewer_seat=0)

            message = {"type": event_type, **data}
            try:
                await self.websocket.send_json(message)
            except Exception:
                pass

    async def _get_human_action(
        self, state: GameState, legal_actions: list[LegalAction]
    ) -> Action:
        """Wait for the human player to send an action via WebSocket."""
        # Send action_required event
        await self._emit_event("action_required", {
            "seat": state.action_on,
            "legal_actions": [la.to_dict() for la in legal_actions],
            "state": state.to_dict(viewer_seat=0),
        })

        # Wait for human input
        loop = asyncio.get_event_loop()
        self._human_action_future = loop.create_future()

        try:
            action = await self._human_action_future
            return action
        finally:
            self._human_action_future = None

    async def _get_bot_action(
        self, state: GameState, legal_actions: list[LegalAction], seat: int
    ) -> Action:
        """Get bot's action with a small delay for realism."""
        await asyncio.sleep(1.0 + (1.5 * __import__("random").random()))
        return await self.bot.get_action(state, legal_actions, seat)

    def _parse_action(self, msg: dict) -> Action:
        """Parse an action from a WebSocket message."""
        action_str = msg.get("action_type", "fold")
        amount = msg.get("amount", 0)

        action_type = ACTION_TYPE_MAP.get(action_str, ActionType.FOLD)
        return Action(type=action_type, amount=amount, player_idx=0)

    async def run(self):
        """Main game loop - keeps playing hands."""
        self._running = True

        await self._emit_event("game_started", {
            "game_id": self.game_id,
            "config": self.config,
        })

        while self._running:
            try:
                result = await self.manager.play_hand()

                if "error" in result:
                    await self._emit_event("game_over", {"reason": result["error"]})
                    break

                # Wait for the player to click "Next Hand"
                loop = asyncio.get_event_loop()
                self._next_hand_future = loop.create_future()
                try:
                    await self._next_hand_future
                finally:
                    self._next_hand_future = None

                # Check if game should continue (cash game: always, unless player is broke)
                human = self.manager.state.get_player(0)
                if human and human.chips <= 0:
                    await self._emit_event("game_over", {"reason": "You ran out of chips!"})
                    break

            except asyncio.CancelledError:
                break
            except Exception as e:
                await self._emit_event("error", {"message": str(e)})
                break

    async def handle_message(self, data: dict):
        """Handle incoming WebSocket message from the client."""
        msg_type = data.get("type", "")

        if msg_type == "action" and self._human_action_future:
            action = self._parse_action(data)
            if not self._human_action_future.done():
                self._human_action_future.set_result(action)

        elif msg_type == "next_hand" and self._next_hand_future:
            if not self._next_hand_future.done():
                self._next_hand_future.set_result(True)

        elif msg_type == "start_game":
            # Start the game loop in the background
            asyncio.create_task(self.run())

        elif msg_type == "leave_game":
            self.stop()
            await self._emit_event("game_over", {"reason": "You left the game"})

        elif msg_type == "request_state":
            if self.manager and self.manager.state:
                legal = get_legal_actions(self.manager.state) if self.manager.state.action_on == 0 else []
                await self._emit_event("state_update", {
                    "state": self.manager.state.to_dict(viewer_seat=0),
                    "legal_actions": [la.to_dict() for la in legal],
                })

    def stop(self):
        self._running = False
        if self._human_action_future and not self._human_action_future.done():
            self._human_action_future.cancel()
        if self._next_hand_future and not self._next_hand_future.done():
            self._next_hand_future.cancel()


# Global game session store
game_sessions: dict[str, GameSession] = {}


def create_game_session(config: dict) -> str:
    """Create a new game session and return its ID."""
    game_id = str(uuid.uuid4())[:8]
    session = GameSession(game_id, config)
    game_sessions[game_id] = session
    return game_id


def get_game_session(game_id: str) -> GameSession | None:
    return game_sessions.get(game_id)


def remove_game_session(game_id: str):
    session = game_sessions.pop(game_id, None)
    if session:
        session.stop()
