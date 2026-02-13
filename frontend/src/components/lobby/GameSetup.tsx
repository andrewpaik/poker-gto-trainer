import { useState } from 'react';
import type { GameConfig, VariantType, GameModeType, DifficultyType, BotStyleType } from '../../types/game';

interface GameSetupProps {
  onCreateGame: (config: GameConfig) => void;
  loading: boolean;
}

const comingSoonBadge = (
  <span
    style={{
      background: '#555',
      color: '#aaa',
      fontSize: 10,
      padding: '2px 8px',
      borderRadius: 10,
      marginLeft: 8,
    }}
  >
    Coming Soon
  </span>
);

const disabledStyle: React.CSSProperties = {
  opacity: 0.5,
  cursor: 'not-allowed',
  pointerEvents: 'none',
};

export function GameSetup({ onCreateGame, loading }: GameSetupProps) {
  const [showLobbyForm, setShowLobbyForm] = useState(false);
  const [variant, setVariant] = useState<VariantType>('nlh');
  const [numPlayers, setNumPlayers] = useState(6);
  const [buyIn, setBuyIn] = useState(200);
  const [smallBlind, setSmallBlind] = useState(1);
  const [bigBlind, setBigBlind] = useState(2);
  const [gameMode, setGameMode] = useState<GameModeType>('cash');
  const [difficulty, setDifficulty] = useState<DifficultyType>('intermediate');
  const [botStyle, setBotStyle] = useState<BotStyleType>('mixed');
  const [playerName, setPlayerName] = useState('Player');

  const handleSubmit = () => {
    onCreateGame({
      variant,
      num_players: numPlayers,
      buy_in: buyIn,
      small_blind: smallBlind,
      big_blind: bigBlind,
      game_mode: gameMode,
      difficulty,
      bot_style: botStyle,
      player_name: playerName,
    });
  };

  const handleQuickPlay = () => {
    onCreateGame({
      variant: 'nlh',
      num_players: 6,
      buy_in: 200,
      small_blind: 1,
      big_blind: 2,
      game_mode: 'cash',
      difficulty: 'intermediate',
      bot_style: 'mixed',
      player_name: 'Player',
    });
  };

  const labelStyle: React.CSSProperties = {
    color: '#bdc3c7',
    fontSize: 13,
    marginBottom: 4,
    display: 'block',
  };

  const inputStyle: React.CSSProperties = {
    width: '100%',
    padding: '8px 12px',
    borderRadius: 6,
    border: '1px solid #555',
    background: '#2c3e50',
    color: '#fff',
    fontSize: 14,
    boxSizing: 'border-box',
  };

  const selectStyle: React.CSSProperties = {
    ...inputStyle,
    cursor: 'pointer',
  };

  const cardStyle: React.CSSProperties = {
    background: '#1a1a2e',
    borderRadius: 12,
    padding: '24px 20px',
    flex: 1,
    textAlign: 'center',
    border: '1px solid #333',
    transition: 'border-color 0.2s',
  };

  return (
    <div style={{ maxWidth: 620, width: '100%' }}>
      {/* Brand / Hero */}
      <div style={{ textAlign: 'center', marginBottom: 32 }}>
        <h2 style={{ color: '#fff', margin: 0, fontSize: 32, fontWeight: 700 }}>
          Poker GTO Trainer
        </h2>
        <p style={{ color: '#7f8c8d', margin: '8px 0 0', fontSize: 15 }}>
          Master Game Theory Optimal Play
        </p>
      </div>

      {/* Auth buttons */}
      <div style={{ display: 'flex', justifyContent: 'center', gap: 12, marginBottom: 32 }}>
        <button
          disabled
          style={{
            padding: '8px 20px',
            fontSize: 13,
            border: '1px solid #555',
            borderRadius: 6,
            background: 'transparent',
            color: '#aaa',
            ...disabledStyle,
          }}
        >
          Sign In{comingSoonBadge}
        </button>
        <button
          disabled
          style={{
            padding: '8px 20px',
            fontSize: 13,
            border: '1px solid #555',
            borderRadius: 6,
            background: 'transparent',
            color: '#aaa',
            ...disabledStyle,
          }}
        >
          Sign Up{comingSoonBadge}
        </button>
      </div>

      {/* Action cards */}
      <div style={{ display: 'flex', gap: 16, marginBottom: 24 }}>
        {/* Quick Play */}
        <div style={cardStyle}>
          <div style={{ fontSize: 28, marginBottom: 8 }}>&#9889;</div>
          <div style={{ color: '#fff', fontWeight: 600, fontSize: 15, marginBottom: 6 }}>Quick Play</div>
          <p style={{ color: '#7f8c8d', fontSize: 12, margin: '0 0 14px' }}>
            Jump into a game with default settings
          </p>
          <button
            onClick={handleQuickPlay}
            disabled={loading}
            style={{
              padding: '10px 24px',
              fontSize: 14,
              fontWeight: 'bold',
              border: 'none',
              borderRadius: 8,
              cursor: loading ? 'not-allowed' : 'pointer',
              color: '#fff',
              background: loading ? '#555' : 'linear-gradient(135deg, #27ae60, #2ecc71)',
              width: '100%',
            }}
          >
            {loading ? 'Starting...' : 'Play Now'}
          </button>
        </div>

        {/* Create Lobby */}
        <div style={cardStyle}>
          <div style={{ fontSize: 28, marginBottom: 8 }}>&#127183;</div>
          <div style={{ color: '#fff', fontWeight: 600, fontSize: 15, marginBottom: 6 }}>Create Lobby</div>
          <p style={{ color: '#7f8c8d', fontSize: 12, margin: '0 0 14px' }}>
            Customize your game settings
          </p>
          <button
            onClick={() => setShowLobbyForm(!showLobbyForm)}
            style={{
              padding: '10px 24px',
              fontSize: 14,
              fontWeight: 'bold',
              border: 'none',
              borderRadius: 8,
              cursor: 'pointer',
              color: '#fff',
              background: showLobbyForm
                ? 'linear-gradient(135deg, #7f8c8d, #95a5a6)'
                : 'linear-gradient(135deg, #2980b9, #3498db)',
              width: '100%',
            }}
          >
            {showLobbyForm ? 'Close' : 'Configure'}
          </button>
        </div>

        {/* Join Lobby */}
        <div style={{ ...cardStyle, ...disabledStyle }}>
          <div style={{ fontSize: 28, marginBottom: 8 }}>&#128279;</div>
          <div style={{ color: '#fff', fontWeight: 600, fontSize: 15, marginBottom: 6 }}>
            Join Lobby{comingSoonBadge}
          </div>
          <p style={{ color: '#7f8c8d', fontSize: 12, margin: '0 0 14px' }}>
            Enter a lobby code to join friends
          </p>
          <input
            disabled
            placeholder="Lobby code"
            style={{
              ...inputStyle,
              marginBottom: 10,
            }}
          />
          <button
            disabled
            style={{
              padding: '10px 24px',
              fontSize: 14,
              fontWeight: 'bold',
              border: 'none',
              borderRadius: 8,
              color: '#fff',
              background: 'linear-gradient(135deg, #8e44ad, #9b59b6)',
              width: '100%',
            }}
          >
            Join
          </button>
        </div>
      </div>

      {/* Create Lobby expanded form */}
      {showLobbyForm && (
        <div
          style={{
            background: '#1a1a2e',
            borderRadius: 12,
            padding: 24,
            marginBottom: 24,
            boxShadow: '0 8px 32px rgba(0,0,0,0.4)',
            border: '1px solid #333',
          }}
        >
          <h3 style={{ color: '#fff', margin: '0 0 16px', fontSize: 16 }}>Game Settings</h3>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <div>
              <label style={labelStyle}>Your Name</label>
              <input
                style={inputStyle}
                value={playerName}
                onChange={(e) => setPlayerName(e.target.value)}
              />
            </div>

            <div style={{ display: 'flex', gap: 12 }}>
              <div style={{ flex: 1 }}>
                <label style={labelStyle}>Variant</label>
                <select style={selectStyle} value={variant} onChange={(e) => setVariant(e.target.value as VariantType)}>
                  <option value="nlh">No-Limit Hold'em</option>
                  <option value="plo">Pot-Limit Omaha</option>
                </select>
              </div>
              <div style={{ flex: 1 }}>
                <label style={labelStyle}>Game Mode</label>
                <select style={selectStyle} value={gameMode} onChange={(e) => setGameMode(e.target.value as GameModeType)}>
                  <option value="cash">Cash Game</option>
                  <option value="tournament">Tournament</option>
                </select>
              </div>
            </div>

            <div style={{ display: 'flex', gap: 12 }}>
              <div style={{ flex: 1 }}>
                <label style={labelStyle}>Players ({numPlayers})</label>
                <input
                  type="range"
                  min={2}
                  max={9}
                  value={numPlayers}
                  onChange={(e) => setNumPlayers(Number(e.target.value))}
                  style={{ width: '100%' }}
                />
              </div>
              <div style={{ flex: 1 }}>
                <label style={labelStyle}>Difficulty</label>
                <select style={selectStyle} value={difficulty} onChange={(e) => setDifficulty(e.target.value as DifficultyType)}>
                  <option value="beginner">Beginner</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="advanced">Advanced</option>
                  <option value="gto">GTO Perfect</option>
                </select>
              </div>
            </div>

            <div>
              <label style={labelStyle}>Opponent Style</label>
              <select style={selectStyle} value={botStyle} onChange={(e) => setBotStyle(e.target.value as BotStyleType)}>
                <option value="gto">Pure GTO</option>
                <option value="mixed">Mixed (GTO + Exploitative)</option>
                <option value="aggressive">Aggressive (Wide + Bluffs)</option>
                <option value="passive">Passive (Tight + Cautious)</option>
              </select>
              <p style={{ color: '#555', fontSize: 11, margin: '4px 0 0' }}>
                {botStyle === 'gto' && 'Strict solver ranges, standard sizing, no deviations.'}
                {botStyle === 'mixed' && 'GTO foundation with semi-bluffs, traps, and varied sizing.'}
                {botStyle === 'aggressive' && 'Wider opens, frequent 3-bets, larger bets, more bluffs.'}
                {botStyle === 'passive' && 'Tighter ranges, more calling, smaller bet sizes.'}
              </p>
            </div>

            <div style={{ display: 'flex', gap: 12 }}>
              <div style={{ flex: 1 }}>
                <label style={labelStyle}>Buy-In ($)</label>
                <input
                  type="number"
                  style={inputStyle}
                  value={buyIn}
                  min={1}
                  onChange={(e) => setBuyIn(Number(e.target.value))}
                />
              </div>
              <div style={{ flex: 1 }}>
                <label style={labelStyle}>Small Blind ($)</label>
                <input
                  type="number"
                  style={inputStyle}
                  value={smallBlind}
                  min={1}
                  onChange={(e) => {
                    const sb = Number(e.target.value);
                    setSmallBlind(sb);
                    setBigBlind(sb * 2);
                  }}
                />
              </div>
              <div style={{ flex: 1 }}>
                <label style={labelStyle}>Big Blind ($)</label>
                <input
                  type="number"
                  style={inputStyle}
                  value={bigBlind}
                  min={1}
                  onChange={(e) => setBigBlind(Number(e.target.value))}
                />
              </div>
            </div>

            <div style={{ display: 'flex', gap: 12, alignItems: 'center' }}>
              <button
                onClick={handleSubmit}
                disabled={loading}
                style={{
                  padding: '12px 24px',
                  fontSize: 16,
                  fontWeight: 'bold',
                  border: 'none',
                  borderRadius: 8,
                  cursor: loading ? 'not-allowed' : 'pointer',
                  color: '#fff',
                  background: loading ? '#7f8c8d' : 'linear-gradient(135deg, #e74c3c, #c0392b)',
                  flex: 1,
                  transition: 'all 0.2s',
                }}
              >
                {loading ? 'Creating...' : 'Start Game'}
              </button>
              <button
                onClick={() => setShowLobbyForm(false)}
                style={{
                  padding: '12px 16px',
                  fontSize: 14,
                  border: 'none',
                  borderRadius: 8,
                  cursor: 'pointer',
                  color: '#7f8c8d',
                  background: 'transparent',
                }}
              >
                Back
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Social section */}
      <div style={{ textAlign: 'center', marginBottom: 24 }}>
        <button
          disabled
          style={{
            padding: '10px 24px',
            fontSize: 13,
            border: '1px solid #555',
            borderRadius: 8,
            background: 'transparent',
            color: '#aaa',
            ...disabledStyle,
          }}
        >
          &#128279; Invite Friends{comingSoonBadge}
        </button>
      </div>

      {/* Footer links */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'center',
          gap: 24,
          color: '#555',
          fontSize: 13,
        }}
      >
        <span style={disabledStyle}>
          Stats{comingSoonBadge}
        </span>
        <span style={{ color: '#333' }}>|</span>
        <span style={disabledStyle}>
          Leaderboard{comingSoonBadge}
        </span>
        <span style={{ color: '#333' }}>|</span>
        <span style={disabledStyle}>
          Settings{comingSoonBadge}
        </span>
      </div>
    </div>
  );
}
