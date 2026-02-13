import { useCallback, useEffect, useRef } from 'react';
import { useGameStore } from '../store/gameStore';
import type { ActionTypeStr, ServerMessage } from '../types/game';

const WS_BASE = 'ws://localhost:8000';

export function useWebSocket() {
  const wsRef = useRef<WebSocket | null>(null);
  const { gameId, setConnected, processServerMessage, addMessage } = useGameStore();

  const connect = useCallback(
    (id: string) => {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.close();
      }

      const ws = new WebSocket(`${WS_BASE}/ws/game/${id}`);
      wsRef.current = ws;

      ws.onopen = () => {
        setConnected(true);
        addMessage('Connected to server');
      };

      ws.onmessage = (event) => {
        try {
          const msg: ServerMessage = JSON.parse(event.data);
          processServerMessage(msg);
        } catch {
          console.error('Failed to parse message:', event.data);
        }
      };

      ws.onclose = () => {
        setConnected(false);
        addMessage('Disconnected from server');
      };

      ws.onerror = () => {
        addMessage('WebSocket error');
      };
    },
    [setConnected, processServerMessage, addMessage],
  );

  const send = useCallback((data: Record<string, unknown>) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(data));
    }
  }, []);

  const sendAction = useCallback(
    (actionType: ActionTypeStr, amount: number = 0) => {
      send({ type: 'action', action_type: actionType, amount });
    },
    [send],
  );

  const startGame = useCallback(() => {
    send({ type: 'start_game' });
  }, [send]);

  const requestState = useCallback(() => {
    send({ type: 'request_state' });
  }, [send]);

  const sendNextHand = useCallback(() => {
    send({ type: 'next_hand' });
  }, [send]);

  const sendLeaveGame = useCallback(() => {
    send({ type: 'leave_game' });
  }, [send]);

  useEffect(() => {
    return () => {
      wsRef.current?.close();
    };
  }, []);

  return { connect, send, sendAction, startGame, requestState, sendNextHand, sendLeaveGame };
}
