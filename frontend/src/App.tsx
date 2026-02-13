import { useState, useCallback } from 'react';
import { useGameStore } from './store/gameStore';
import { useWebSocket } from './hooks/useWebSocket';
import { createGame } from './api/gameApi';
import { GameSetup } from './components/lobby/GameSetup';
import { PokerTable } from './components/table/PokerTable';
import type { GameConfig, ActionTypeStr } from './types/game';

function App() {
  const [loading, setLoading] = useState(false);
  const { gameId, setGameId, connected, handPhase, messages, reset } = useGameStore();
  const { connect, sendAction, startGame, sendNextHand, sendLeaveGame } = useWebSocket();

  const handleCreateGame = useCallback(
    async (config: GameConfig) => {
      setLoading(true);
      try {
        const res = await createGame(config);
        setGameId(res.game_id);
        connect(res.game_id);

        // Wait for connection, then start
        setTimeout(() => {
          startGame();
        }, 500);
      } catch (err) {
        console.error('Failed to create game:', err);
        alert('Failed to create game. Is the backend running?');
      } finally {
        setLoading(false);
      }
    },
    [connect, setGameId, startGame],
  );

  const handleAction = useCallback(
    (actionType: ActionTypeStr, amount?: number) => {
      sendAction(actionType, amount || 0);
    },
    [sendAction],
  );

  const handleExitGame = useCallback(() => {
    sendLeaveGame();
    reset();
  }, [sendLeaveGame, reset]);

  const showLobby = !gameId || handPhase === 'lobby';

  return (
    <div
      style={{
        minHeight: '100vh',
        background: '#0a0a1a',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
      }}
    >
      {/* Header */}
      <header
        style={{
          width: '100%',
          padding: '12px 24px',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          borderBottom: '1px solid #333',
          boxSizing: 'border-box',
        }}
      >
        <h1 style={{ color: '#fff', margin: 0, fontSize: 18 }}>
          Poker GTO Trainer
        </h1>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          {gameId && (
            <span style={{ color: '#7f8c8d', fontSize: 12 }}>Game: {gameId}</span>
          )}
          <span
            style={{
              width: 8,
              height: 8,
              borderRadius: '50%',
              background: connected ? '#2ecc71' : '#e74c3c',
              display: 'inline-block',
            }}
          />
        </div>
      </header>

      {/* Main content */}
      <main
        style={{
          flex: 1,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: showLobby ? 'center' : 'flex-start',
          padding: 24,
          width: '100%',
          maxWidth: 1000,
          boxSizing: 'border-box',
        }}
      >
        {showLobby ? (
          <GameSetup onCreateGame={handleCreateGame} loading={loading} />
        ) : (
          <PokerTable onAction={handleAction} onNextHand={sendNextHand} onExitGame={handleExitGame} />
        )}
      </main>

      {/* Message log */}
      {!showLobby && messages.length > 0 && (
        <div
          style={{
            width: '100%',
            maxWidth: 1000,
            maxHeight: 150,
            overflowY: 'auto',
            padding: '8px 24px',
            borderTop: '1px solid #333',
            boxSizing: 'border-box',
          }}
        >
          {messages.map((msg, i) => (
            <div key={i} style={{ color: '#7f8c8d', fontSize: 12, lineHeight: 1.6 }}>
              {msg}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default App;
