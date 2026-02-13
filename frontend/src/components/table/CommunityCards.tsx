import { motion } from 'framer-motion';
import type { Card as CardType } from '../../types/game';
import { Card } from '../cards/Card';

interface CommunityCardsProps {
  cards: CardType[];
  pot: number;
}

export function CommunityCards({ cards, pot }: CommunityCardsProps) {
  return (
    <div
      style={{
        position: 'absolute',
        top: '45%',
        left: '50%',
        transform: 'translate(-50%, -50%)',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        gap: 10,
        zIndex: 5,
      }}
    >
      {/* Community cards */}
      <div style={{ display: 'flex', gap: 6 }}>
        {cards.map((card, i) => (
          <motion.div
            key={i}
            initial={{ y: -30, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ delay: i * 0.1, duration: 0.3 }}
          >
            <Card card={card} size="medium" />
          </motion.div>
        ))}
      </div>

      {/* Pot display */}
      {pot > 0 && (
        <motion.div
          initial={{ scale: 0 }}
          animate={{ scale: 1 }}
          style={{
            background: 'rgba(0,0,0,0.6)',
            color: '#f1c40f',
            padding: '6px 16px',
            borderRadius: 20,
            fontSize: 16,
            fontWeight: 'bold',
            backdropFilter: 'blur(4px)',
          }}
        >
          Pot: ${pot.toLocaleString()}
        </motion.div>
      )}
    </div>
  );
}
