export type Suit = 'c' | 'd' | 'h' | 's';
export type Rank = '2' | '3' | '4' | '5' | '6' | '7' | '8' | '9' | 'T' | 'J' | 'Q' | 'K' | 'A';

export interface Card {
  rank: Rank | '?';
  suit: Suit | '?';
}

export type PlayerStatusType = 'active' | 'folded' | 'all_in' | 'sitting_out';

export interface Player {
  name: string;
  seat: number;
  chips: number;
  hole_cards: Card[];
  status: PlayerStatusType;
  current_bet: number;
  total_bet: number;
  is_human: boolean;
  is_dealer: boolean;
}

export interface SidePot {
  amount: number;
  eligible: number[];
}

export type StreetType = 'preflop' | 'flop' | 'turn' | 'river' | 'showdown';
export type VariantType = 'nlh' | 'plo';
export type GameModeType = 'cash' | 'tournament';
export type DifficultyType = 'beginner' | 'intermediate' | 'advanced' | 'gto';
export type BotStyleType = 'gto' | 'mixed' | 'aggressive' | 'passive';
export type ActionTypeStr = 'fold' | 'check' | 'call' | 'bet' | 'raise' | 'all_in';

export interface GameState {
  variant: VariantType;
  players: Player[];
  community_cards: Card[];
  pot: number;
  side_pots: SidePot[];
  current_street: StreetType;
  action_on: number;
  dealer_seat: number;
  small_blind: number;
  big_blind: number;
  min_raise: number;
  hand_number: number;
  game_mode: GameModeType;
}

export interface LegalAction {
  type: ActionTypeStr;
  min_amount: number;
  max_amount: number;
}

export interface ServerMessage {
  type: string;
  state?: GameState;
  legal_actions?: LegalAction[];
  [key: string]: unknown;
}

export interface ShowdownResult {
  winners: Array<{
    seat: number;
    name: string;
    amount: number;
    hand: string;
    cards?: string[];
  }>;
  pot: number;
  community?: string[];
  showdown_hands?: Array<{
    seat: number;
    name: string;
    cards: string[];
    hand: string;
  }>;
}

export interface HandAnalysisEntry {
  street: string;
  your_action: string;
  amount: number;
  gto_recommendation: string;
  gto_amount: number | null;
  reasoning: string;
}

export interface GameConfig {
  variant: VariantType;
  num_players: number;
  buy_in: number;
  small_blind: number;
  big_blind: number;
  game_mode: GameModeType;
  difficulty: DifficultyType;
  bot_style: BotStyleType;
  player_name: string;
}
