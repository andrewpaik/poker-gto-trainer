import { motion } from 'framer-motion';
import type { Card as CardType } from '../../types/game';

const SUIT_COLORS: Record<string, string> = {
  h: '#e74c3c',
  d: '#3498db',
  c: '#2ecc71',
  s: '#2c3e50',
};

const SUIT_SYMBOLS: Record<string, string> = {
  h: '\u2665',
  d: '\u2666',
  c: '\u2663',
  s: '\u2660',
};

interface CardProps {
  card: CardType;
  faceDown?: boolean;
  size?: 'small' | 'medium' | 'large';
}

export function Card({ card, faceDown = false, size = 'medium' }: CardProps) {
  const isHidden = faceDown || card.rank === '?';

  const sizeStyles = {
    small: { width: 40, height: 56, fontSize: 12 },
    medium: { width: 56, height: 80, fontSize: 16 },
    large: { width: 72, height: 100, fontSize: 20 },
  };

  const s = sizeStyles[size];

  if (isHidden) {
    return (
      <motion.div
        initial={{ scale: 0.8, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        style={{
          width: s.width,
          height: s.height,
          borderRadius: 6,
          background: 'linear-gradient(135deg, #1a5276, #2980b9)',
          border: '2px solid #fff',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          boxShadow: '0 2px 8px rgba(0,0,0,0.3)',
        }}
      >
        <span style={{ color: '#fff', fontSize: s.fontSize + 4, fontWeight: 'bold' }}>?</span>
      </motion.div>
    );
  }

  const color = SUIT_COLORS[card.suit] || '#333';
  const symbol = SUIT_SYMBOLS[card.suit] || '';

  return (
    <motion.div
      initial={{ scale: 0.8, opacity: 0, rotateY: 180 }}
      animate={{ scale: 1, opacity: 1, rotateY: 0 }}
      transition={{ duration: 0.3 }}
      style={{
        width: s.width,
        height: s.height,
        borderRadius: 6,
        background: '#fff',
        border: '2px solid #ddd',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        boxShadow: '0 2px 8px rgba(0,0,0,0.2)',
        cursor: 'default',
        userSelect: 'none',
      }}
    >
      <span style={{ color, fontSize: s.fontSize, fontWeight: 'bold', lineHeight: 1 }}>
        {card.rank}
      </span>
      <span style={{ color, fontSize: s.fontSize - 2, lineHeight: 1 }}>{symbol}</span>
    </motion.div>
  );
}
