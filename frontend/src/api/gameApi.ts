import type { GameConfig } from '../types/game';

const API_BASE = 'http://localhost:8000/api';

export async function createGame(config: GameConfig): Promise<{ game_id: string; message: string }> {
  const res = await fetch(`${API_BASE}/game/create`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(config),
  });
  if (!res.ok) {
    throw new Error(`Failed to create game: ${res.statusText}`);
  }
  return res.json();
}

export async function getGameState(gameId: string) {
  const res = await fetch(`${API_BASE}/game/${gameId}/state`);
  if (!res.ok) {
    throw new Error(`Failed to get state: ${res.statusText}`);
  }
  return res.json();
}
