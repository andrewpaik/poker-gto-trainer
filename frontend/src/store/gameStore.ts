import { create } from 'zustand';
import type { GameState, LegalAction, ShowdownResult, ServerMessage, HandAnalysisEntry } from '../types/game';

type HandPhase = 'lobby' | 'playing' | 'showdown' | 'waiting';

interface GameStore {
  // Connection
  gameId: string | null;
  connected: boolean;

  // Game state
  state: GameState | null;
  legalActions: LegalAction[];
  isMyTurn: boolean;
  handPhase: HandPhase;

  // Showdown
  lastShowdown: ShowdownResult | null;

  // GTO Analysis
  handAnalysis: HandAnalysisEntry[] | null;

  // Messages log
  messages: string[];

  // Actions
  setGameId: (id: string) => void;
  setConnected: (connected: boolean) => void;
  processServerMessage: (msg: ServerMessage) => void;
  setHandPhase: (phase: HandPhase) => void;
  addMessage: (msg: string) => void;
  reset: () => void;
}

export const useGameStore = create<GameStore>((set, get) => ({
  gameId: null,
  connected: false,
  state: null,
  legalActions: [],
  isMyTurn: false,
  handPhase: 'lobby',
  lastShowdown: null,
  handAnalysis: null,
  messages: [],

  setGameId: (id) => set({ gameId: id }),
  setConnected: (connected) => set({ connected }),
  setHandPhase: (phase) => set({ handPhase: phase }),

  addMessage: (msg) =>
    set((s) => ({ messages: [...s.messages.slice(-49), msg] })),

  reset: () =>
    set({
      gameId: null,
      connected: false,
      state: null,
      legalActions: [],
      isMyTurn: false,
      handPhase: 'lobby',
      lastShowdown: null,
      handAnalysis: null,
      messages: [],
    }),

  processServerMessage: (msg) => {
    const { addMessage } = get();

    switch (msg.type) {
      case 'game_started':
        set({ handPhase: 'waiting' });
        addMessage('Game started!');
        break;

      case 'new_hand':
        set({
          state: msg.state || null,
          handPhase: 'playing',
          lastShowdown: null,
          handAnalysis: null,
          legalActions: [],
          isMyTurn: false,
        });
        addMessage(`Hand #${(msg as { hand_number?: number }).hand_number || '?'} dealt`);
        break;

      case 'action_required':
        set({
          state: msg.state || get().state,
          legalActions: msg.legal_actions || [],
          isMyTurn: true,
        });
        break;

      case 'player_acted': {
        const action = msg.action as { type: string; amount: number; player_idx: number } | undefined;
        set({
          state: msg.state || get().state,
          isMyTurn: false,
          legalActions: [],
        });
        if (action) {
          const seat = (msg as { seat?: number }).seat ?? action.player_idx;
          const player = get().state?.players.find((p) => p.seat === seat);
          const name = player?.name || `Seat ${seat}`;
          if (action.type === 'fold') {
            addMessage(`${name} folds`);
          } else if (action.type === 'check') {
            addMessage(`${name} checks`);
          } else if (action.type === 'call') {
            addMessage(`${name} calls ${action.amount}`);
          } else if (action.type === 'bet') {
            addMessage(`${name} bets ${action.amount}`);
          } else if (action.type === 'raise') {
            addMessage(`${name} raises to ${action.amount}`);
          } else if (action.type === 'all_in') {
            addMessage(`${name} goes all-in`);
          }
        }
        break;
      }

      case 'street_dealt': {
        const street = (msg as { street?: string }).street || '';
        const cards = (msg as { cards?: Array<{ rank: string; suit: string }> }).cards || [];
        set({ state: msg.state || get().state });
        const cardStr = cards.map((c) => `${c.rank}${c.suit}`).join(' ');
        addMessage(`${street.charAt(0).toUpperCase() + street.slice(1)}: ${cardStr}`);
        break;
      }

      case 'showdown': {
        const result = msg as unknown as ShowdownResult & { type: string; state?: GameState };
        set({
          state: result.state || get().state,
          lastShowdown: result,
          handPhase: 'showdown',
          isMyTurn: false,
          legalActions: [],
        });
        if (result.winners) {
          for (const w of result.winners) {
            addMessage(`${w.name} wins ${w.amount} with ${w.hand}`);
          }
        }
        break;
      }

      case 'hand_analysis': {
        const analysisData = (msg as { analysis?: HandAnalysisEntry[] }).analysis || [];
        set({ handAnalysis: analysisData });
        addMessage('GTO analysis available');
        break;
      }

      case 'game_over': {
        const reason = (msg as { reason?: string }).reason || 'Game over';
        set({ handPhase: 'lobby' });
        addMessage(reason);
        break;
      }

      case 'state_update':
        set({
          state: msg.state || get().state,
          legalActions: msg.legal_actions || [],
          isMyTurn: (msg.legal_actions?.length ?? 0) > 0,
        });
        break;

      case 'error': {
        const errorMsg = (msg as { message?: string }).message || 'Unknown error';
        addMessage(`Error: ${errorMsg}`);
        break;
      }

      default:
        break;
    }
  },
}));
