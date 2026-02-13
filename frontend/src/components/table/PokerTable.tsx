import { useState } from 'react';
import { useGameStore } from '../../store/gameStore';
import { PlayerSeat } from './PlayerSeat';
import { CommunityCards } from './CommunityCards';
import { ActionPanel } from './ActionPanel';
import type { ActionTypeStr } from '../../types/game';

// Seat positions around an elliptical table (percentage-based)
// Arranged for 2-9 players; positions are pre-calculated for visual balance
const SEAT_POSITIONS: Record<number, Array<{ x: number; y: number }>> = {
  2: [
    { x: 50, y: 82 },
    { x: 50, y: 12 },
  ],
  3: [
    { x: 50, y: 82 },
    { x: 18, y: 25 },
    { x: 82, y: 25 },
  ],
  4: [
    { x: 50, y: 82 },
    { x: 12, y: 50 },
    { x: 50, y: 12 },
    { x: 88, y: 50 },
  ],
  5: [
    { x: 50, y: 82 },
    { x: 12, y: 60 },
    { x: 25, y: 12 },
    { x: 75, y: 12 },
    { x: 88, y: 60 },
  ],
  6: [
    { x: 50, y: 82 },
    { x: 12, y: 65 },
    { x: 12, y: 28 },
    { x: 50, y: 12 },
    { x: 88, y: 28 },
    { x: 88, y: 65 },
  ],
  7: [
    { x: 50, y: 82 },
    { x: 12, y: 65 },
    { x: 12, y: 28 },
    { x: 35, y: 10 },
    { x: 65, y: 10 },
    { x: 88, y: 28 },
    { x: 88, y: 65 },
  ],
  8: [
    { x: 50, y: 82 },
    { x: 15, y: 72 },
    { x: 8, y: 42 },
    { x: 25, y: 12 },
    { x: 50, y: 8 },
    { x: 75, y: 12 },
    { x: 92, y: 42 },
    { x: 85, y: 72 },
  ],
  9: [
    { x: 50, y: 82 },
    { x: 15, y: 72 },
    { x: 8, y: 42 },
    { x: 20, y: 12 },
    { x: 50, y: 6 },
    { x: 80, y: 12 },
    { x: 92, y: 42 },
    { x: 85, y: 72 },
    { x: 50, y: 92 },
  ],
};

interface PokerTableProps {
  onAction: (actionType: ActionTypeStr, amount?: number) => void;
  onNextHand: () => void;
  onExitGame: () => void;
}

export function PokerTable({ onAction, onNextHand, onExitGame }: PokerTableProps) {
  const [exitHover, setExitHover] = useState(false);
  const state = useGameStore((s) => s.state);
  const legalActions = useGameStore((s) => s.legalActions);
  const isMyTurn = useGameStore((s) => s.isMyTurn);
  const lastShowdown = useGameStore((s) => s.lastShowdown);
  const handAnalysis = useGameStore((s) => s.handAnalysis);
  const handPhase = useGameStore((s) => s.handPhase);

  if (!state) {
    return (
      <div
        style={{
          width: '100%',
          height: 500,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          color: '#fff',
          fontSize: 18,
        }}
      >
        Waiting for game to start...
      </div>
    );
  }

  const numPlayers = state.players.length;
  const positions = SEAT_POSITIONS[numPlayers] || SEAT_POSITIONS[6];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 16 }}>
      {/* Table area */}
      <div
        style={{
          position: 'relative',
          width: 800,
          height: 500,
          background: 'radial-gradient(ellipse at center, #1a6b3c 0%, #145a2f 60%, #0d4020 100%)',
          borderRadius: '50%',
          border: '8px solid #5d3a1a',
          boxShadow: 'inset 0 0 40px rgba(0,0,0,0.3), 0 8px 32px rgba(0,0,0,0.5)',
          overflow: 'visible',
        }}
      >
        {/* Exit Game button */}
        <button
          onClick={onExitGame}
          onMouseEnter={() => setExitHover(true)}
          onMouseLeave={() => setExitHover(false)}
          style={{
            position: 'absolute',
            top: 12,
            right: 24,
            zIndex: 10,
            padding: '6px 14px',
            fontSize: 12,
            fontWeight: 600,
            border: '1px solid rgba(255,255,255,0.2)',
            borderRadius: 6,
            cursor: 'pointer',
            color: '#fff',
            background: exitHover ? 'rgba(231,76,60,0.85)' : 'rgba(0,0,0,0.35)',
            transition: 'background 0.2s',
          }}
        >
          Exit Game
        </button>

        {/* Players */}
        {state.players.map((player, i) => (
          <PlayerSeat
            key={player.seat}
            player={player}
            isActive={state.action_on === player.seat}
            position={positions[i] || { x: 50, y: 50 }}
          />
        ))}

        {/* Community cards and pot */}
        <CommunityCards cards={state.community_cards} pot={state.pot} />
      </div>

      {/* Showdown info */}
      {handPhase === 'showdown' && lastShowdown && (
        <div
          style={{
            background: 'rgba(0,0,0,0.85)',
            color: '#fff',
            padding: '16px 24px',
            borderRadius: 8,
            textAlign: 'center',
            maxWidth: 700,
            border: '1px solid #f1c40f',
          }}
        >
          <div style={{ fontSize: 16, fontWeight: 'bold', marginBottom: 8, color: '#f1c40f' }}>
            Showdown
          </div>
          {lastShowdown.winners?.map((w, i) => (
            <div key={i} style={{ fontSize: 15, marginBottom: 4 }}>
              <strong style={{ color: '#2ecc71' }}>{w.name}</strong> wins{' '}
              <strong>${w.amount}</strong> with <em>{w.hand}</em>
              {w.cards && (
                <span style={{ color: '#aaa', marginLeft: 8 }}>
                  [{w.cards.join(' ')}]
                </span>
              )}
            </div>
          ))}
          {lastShowdown.showdown_hands && (
            <div style={{ marginTop: 10, borderTop: '1px solid #555', paddingTop: 8 }}>
              <div style={{ fontSize: 12, color: '#999', marginBottom: 4 }}>All Hands:</div>
              {lastShowdown.showdown_hands.map((h, i) => (
                <div key={i} style={{ fontSize: 13, marginBottom: 2 }}>
                  <strong>{h.name}</strong>: {h.cards.join(' ')} &mdash;{' '}
                  <em style={{ color: '#ddd' }}>{h.hand}</em>
                </div>
              ))}
            </div>
          )}
          <button
            onClick={onNextHand}
            style={{
              marginTop: 12,
              padding: '8px 24px',
              background: '#2ecc71',
              color: '#000',
              border: 'none',
              borderRadius: 6,
              fontSize: 14,
              fontWeight: 'bold',
              cursor: 'pointer',
            }}
          >
            Next Hand
          </button>
        </div>
      )}

      {/* GTO Analysis Panel */}
      {handPhase === 'showdown' && handAnalysis && handAnalysis.length > 0 && (
        <div
          style={{
            background: 'rgba(0,0,40,0.9)',
            color: '#fff',
            padding: '16px 24px',
            borderRadius: 8,
            maxWidth: 700,
            border: '1px solid #3498db',
          }}
        >
          <div style={{ fontSize: 14, fontWeight: 'bold', marginBottom: 8, color: '#3498db' }}>
            GTO Analysis
          </div>
          {handAnalysis.map((entry, i) => {
            const isMatch =
              entry.gto_recommendation.toLowerCase().startsWith(entry.your_action);
            return (
              <div
                key={i}
                style={{
                  marginBottom: 12,
                  fontSize: 13,
                  padding: '8px 10px',
                  borderLeft: `3px solid ${isMatch ? '#2ecc71' : '#e74c3c'}`,
                  background: 'rgba(255,255,255,0.03)',
                  borderRadius: '0 4px 4px 0',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div>
                    <strong style={{ color: '#e67e22' }}>{entry.street.toUpperCase()}</strong>
                    {' \u2014 '}
                    You: <strong>{entry.your_action}</strong>
                    {entry.amount > 0 && (
                      <span style={{ color: '#ccc' }}> ${entry.amount}</span>
                    )}
                  </div>
                  <div>
                    GTO:{' '}
                    <strong style={{ color: '#2ecc71', fontSize: 14 }}>
                      {entry.gto_recommendation}
                    </strong>
                    {entry.gto_amount != null && entry.gto_amount > 0 && (
                      <span style={{ color: '#f1c40f', fontWeight: 'bold', marginLeft: 4 }}>
                        ${entry.gto_amount}
                      </span>
                    )}
                  </div>
                </div>
                <div style={{ color: '#aaa', fontSize: 12, marginTop: 4, lineHeight: 1.5 }}>
                  {entry.reasoning}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Action panel */}
      {isMyTurn && (
        <ActionPanel legalActions={legalActions} pot={state.pot} onAction={onAction} />
      )}
    </div>
  );
}
