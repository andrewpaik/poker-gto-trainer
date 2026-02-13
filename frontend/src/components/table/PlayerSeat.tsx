import { motion } from 'framer-motion';
import type { Player } from '../../types/game';
import { Card } from '../cards/Card';

interface PlayerSeatProps {
  player: Player;
  isActive: boolean;
  position: { x: number; y: number };
}

export function PlayerSeat({ player, isActive, position }: PlayerSeatProps) {
  const isFolded = player.status === 'folded';
  const isSittingOut = player.status === 'sitting_out';
  const isAllIn = player.status === 'all_in';

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.8 }}
      animate={{ opacity: isSittingOut ? 0.4 : 1, scale: 1 }}
      style={{
        position: 'absolute',
        left: `${position.x}%`,
        top: `${position.y}%`,
        transform: 'translate(-50%, -50%)',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        gap: 4,
        zIndex: 10,
      }}
    >
      {/* Cards */}
      <div style={{ display: 'flex', gap: 2, opacity: isFolded ? 0.3 : 1 }}>
        {player.hole_cards.map((card, i) => (
          <Card key={i} card={card} size="small" />
        ))}
        {player.hole_cards.length === 0 && !isSittingOut && (
          <>
            <Card card={{ rank: '?', suit: '?' }} faceDown size="small" />
            <Card card={{ rank: '?', suit: '?' }} faceDown size="small" />
          </>
        )}
      </div>

      {/* Name plate */}
      <div
        style={{
          background: isActive ? '#f39c12' : player.is_human ? '#2980b9' : '#34495e',
          color: '#fff',
          padding: '4px 10px',
          borderRadius: 6,
          fontSize: 12,
          fontWeight: 'bold',
          textAlign: 'center',
          minWidth: 80,
          border: isActive ? '2px solid #f1c40f' : '2px solid transparent',
          boxShadow: isActive ? '0 0 12px rgba(243, 156, 18, 0.5)' : 'none',
        }}
      >
        <div>{player.name}</div>
        <div style={{ fontSize: 11, opacity: 0.9 }}>
          ${player.chips.toLocaleString()}
        </div>
      </div>

      {/* Status indicators */}
      {isFolded && (
        <span style={{ fontSize: 10, color: '#e74c3c', fontWeight: 'bold' }}>FOLDED</span>
      )}
      {isAllIn && (
        <span style={{ fontSize: 10, color: '#f39c12', fontWeight: 'bold' }}>ALL-IN</span>
      )}

      {/* Current bet */}
      {player.current_bet > 0 && (
        <motion.div
          initial={{ scale: 0 }}
          animate={{ scale: 1 }}
          style={{
            background: '#2c3e50',
            color: '#f1c40f',
            padding: '2px 8px',
            borderRadius: 10,
            fontSize: 11,
            fontWeight: 'bold',
          }}
        >
          ${player.current_bet}
        </motion.div>
      )}

      {/* Dealer button */}
      {player.is_dealer && (
        <div
          style={{
            position: 'absolute',
            top: -8,
            right: -8,
            width: 20,
            height: 20,
            borderRadius: '50%',
            background: '#fff',
            color: '#2c3e50',
            fontSize: 10,
            fontWeight: 'bold',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            border: '2px solid #2c3e50',
          }}
        >
          D
        </div>
      )}
    </motion.div>
  );
}
