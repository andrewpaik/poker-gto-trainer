import { useState, useMemo } from 'react';
import type { LegalAction, ActionTypeStr } from '../../types/game';
import { useGameStore } from '../../store/gameStore';

interface ActionPanelProps {
  legalActions: LegalAction[];
  pot: number;
  onAction: (actionType: ActionTypeStr, amount?: number) => void;
}

export function ActionPanel({ legalActions, pot, onAction }: ActionPanelProps) {
  const isMyTurn = useGameStore((s) => s.isMyTurn);

  const raiseAction = useMemo(
    () => legalActions.find((a) => a.type === 'raise' || a.type === 'bet'),
    [legalActions],
  );

  const [betAmount, setBetAmount] = useState(raiseAction?.min_amount || 0);

  if (!isMyTurn || legalActions.length === 0) return null;

  const canFold = legalActions.some((a) => a.type === 'fold');
  const canCheck = legalActions.some((a) => a.type === 'check');
  const canCall = legalActions.some((a) => a.type === 'call' || a.type === 'all_in');
  const callAction = legalActions.find((a) => a.type === 'call' || a.type === 'all_in');
  const canRaise = !!raiseAction;

  const presets = pot > 0
    ? [
        { label: '1/3 Pot', value: Math.max(raiseAction?.min_amount || 0, Math.round(pot * 0.33)) },
        { label: '1/2 Pot', value: Math.max(raiseAction?.min_amount || 0, Math.round(pot * 0.5)) },
        { label: '3/4 Pot', value: Math.max(raiseAction?.min_amount || 0, Math.round(pot * 0.75)) },
        { label: 'Pot', value: Math.max(raiseAction?.min_amount || 0, pot) },
      ]
    : [];

  const btnStyle = (color: string, disabled = false): React.CSSProperties => ({
    padding: '10px 20px',
    fontSize: 14,
    fontWeight: 'bold',
    border: 'none',
    borderRadius: 8,
    cursor: disabled ? 'not-allowed' : 'pointer',
    color: '#fff',
    background: disabled ? '#7f8c8d' : color,
    opacity: disabled ? 0.5 : 1,
    transition: 'all 0.15s',
    minWidth: 80,
  });

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        gap: 10,
        padding: 16,
        background: 'rgba(0,0,0,0.7)',
        borderRadius: 12,
        backdropFilter: 'blur(10px)',
      }}
    >
      {/* Bet sizing */}
      {canRaise && raiseAction && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8, width: '100%' }}>
          <div style={{ display: 'flex', gap: 6, justifyContent: 'center', flexWrap: 'wrap' }}>
            {presets.map((p) => (
              <button
                key={p.label}
                onClick={() => setBetAmount(Math.min(p.value, raiseAction.max_amount))}
                style={{
                  padding: '4px 10px',
                  fontSize: 11,
                  border: '1px solid #fff',
                  borderRadius: 4,
                  background: 'transparent',
                  color: '#fff',
                  cursor: 'pointer',
                }}
              >
                {p.label}
              </button>
            ))}
            <button
              onClick={() => setBetAmount(raiseAction.max_amount)}
              style={{
                padding: '4px 10px',
                fontSize: 11,
                border: '1px solid #f39c12',
                borderRadius: 4,
                background: 'transparent',
                color: '#f39c12',
                cursor: 'pointer',
              }}
            >
              All-In
            </button>
          </div>

          <input
            type="range"
            min={raiseAction.min_amount}
            max={raiseAction.max_amount}
            value={betAmount}
            onChange={(e) => setBetAmount(Number(e.target.value))}
            style={{ width: '100%' }}
          />

          <div style={{ color: '#fff', fontSize: 13, textAlign: 'center' }}>
            ${betAmount.toLocaleString()}
          </div>
        </div>
      )}

      {/* Action buttons */}
      <div style={{ display: 'flex', gap: 10 }}>
        {canFold && (
          <button style={btnStyle('#e74c3c')} onClick={() => onAction('fold')}>
            Fold
          </button>
        )}
        {canCheck && (
          <button style={btnStyle('#27ae60')} onClick={() => onAction('check')}>
            Check
          </button>
        )}
        {canCall && callAction && (
          <button style={btnStyle('#3498db')} onClick={() => onAction(callAction.type, callAction.min_amount)}>
            Call ${callAction.min_amount}
          </button>
        )}
        {canRaise && raiseAction && (
          <button
            style={btnStyle('#f39c12')}
            onClick={() => {
              const type = raiseAction.type;
              const amt = betAmount === raiseAction.max_amount && betAmount === (legalActions.find(a => a.type === 'all_in')?.max_amount)
                ? betAmount : betAmount;
              onAction(type, amt);
            }}
          >
            {raiseAction.type === 'bet' ? 'Bet' : 'Raise'} ${betAmount}
          </button>
        )}
      </div>
    </div>
  );
}
