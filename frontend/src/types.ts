export type Role = "screen" | "host" | "player";

export interface PlayerQuestion {
  id: number;
  player_name: string;
  text: string;
  correct_answer_text: string;
  included: boolean;
}

export interface QuestionPayload {
  id: number;
  instance_id: string | null;
  number: number;
  total: number;
  text: string | null;
  question_type: "multiple_choice" | "speed_choice" | "buzzer" | string;
  media_type: "none" | "image" | "audio" | string;
  media_url: string | null;
  options: string[] | null;
  time_limit_sec: number;
  points: number;
  is_wager: boolean;
  hidden: boolean;
  target_display_name: string | null;
  is_personal: boolean;
  round_title: string | null;
  round_category: string | null;
  correct_option_index: number | null;
  correct_answer_text: string | null;
}

export interface WagerPayload {
  is_wager: boolean;
  can_wager: boolean;
  submitted_count: number;
  total: number;
  my_amount: number | null;
  submitted_player_ids: number[];
}

export interface AwardEntry {
  key: string;
  title: string;
  emoji: string;
  player_id: number;
  player_name: string;
  team_name: string | null;
  value: number;
  value_label: string;
  detail: string;
}

export interface TimerPayload {
  started_at_ms: number | null;
  deadline_at_ms: number | null;
  remaining_ms: number;
  frozen: boolean;
}

export interface BuzzerPayload {
  winner_id: number | null;
  winner_name: string | null;
  winner_at: string | null;
  failed_player_ids: number[];
  failed_team_ids: number[];
  locked: boolean;
  can_buzz: boolean;
}

export interface GamePlayer {
  id: number;
  name: string;
  team_id: number | null;
  team_name: string | null;
  score: number;
  is_connected: boolean;
}

export interface GameTeam {
  id: number;
  name: string;
  color: string;
  score: number;
}

export interface LeaderboardEntry {
  rank: number;
  id: number;
  name: string;
  score: number;
  color?: string;
  is_current?: boolean;
}

export interface ResultEntry {
  player_id: number;
  player_name: string;
  team_id: number | null;
  team_name: string | null;
  selected_option_index: number | null;
  is_correct: boolean;
  points_awarded: number;
  wager_amount: number | null;
  reaction_ms: number | null;
}

export interface GameState {
  rehearsal: boolean;
  code: string;
  title: string;
  mode: "solo" | "team";
  status: "lobby" | "playing" | "finished";
  phase: string;
  allow_self_answer: boolean;
  version: number;
  server_now_ms: number;
  round: { id: number; index: number; total: number; title: string; category: string } | null;
  rounds: { id: number; title: string; category: string; order_index: number; questions_count: number }[];
  question: QuestionPayload | null;
  timer: TimerPayload;
  buzzer: BuzzerPayload;
  players: GamePlayer[];
  teams: GameTeam[];
  leaderboard: LeaderboardEntry[];
  answered_count: number;
  total_eligible: number;
  answered_player_ids: number[];
  answered_team_ids: number[];
  results: ResultEntry[] | null;
  wager: WagerPayload;
  awards: AwardEntry[];
  can: {
    answer: boolean;
    buzz: boolean;
    wager: boolean;
    is_observer: boolean;
    host: boolean;
    already_answered: boolean;
  };
  viewer: { role: string; player_id: number | null };
  paused_from_phase: string | null;
}

export interface RoomPlayer {
  id: number;
  name: string;
  team_id: number | null;
  team_name: string | null;
  score: number;
  is_connected: boolean;
  telegram_linked: boolean;
}

export interface RoomRound {
  id: number;
  title: string;
  category: string;
  order_index: number;
  questions_count: number;
}

export interface SurveyStatus {
  display_name: string;
  answered_count: number;
  total_questions: number;
  linked_player_id: number | null;
}

export interface RoomInfo {
  code: string;
  title: string;
  mode: "solo" | "team";
  allow_self_answer: boolean;
  status: "lobby" | "playing" | "finished";
  phase: string;
  players: RoomPlayer[];
  teams: GameTeam[];
  rounds: RoomRound[];
  survey_status: SurveyStatus[];
  created_at: string | null;
}

export interface RoomCreated {
  room: RoomInfo;
  host_token: string;
}

export interface PlayerJoined {
  player_id: number;
  player_token: string;
  room_code: string;
  name: string;
  team_id: number | null;
  team_name: string | null;
  telegram_linked: boolean;
}

export interface BindInfo {
  valid: boolean;
  display_name: string | null;
  room_code: string;
  room_title: string;
}

export interface BankQuestion {
  id: number;
  category: string;
  subcategory: string | null;
  difficulty: "easy" | "medium" | "hard";
  question_type: "multiple_choice" | "speed_choice" | "buzzer";
  text: string;
  media_type: "none" | "image" | "audio";
  media_url: string | null;
  options: string[] | null;
  correct_option_index: number | null;
  correct_answer_text: string | null;
  is_wager: boolean;
  source: string;
  times_played: number;
  last_played_at: string | null;
  created_at: string | null;
}

export interface BankList {
  items: BankQuestion[];
  total: number;
  limit: number;
  offset: number;
}

export interface BankQuestionInput {
  category: string;
  subcategory?: string | null;
  difficulty: "easy" | "medium" | "hard";
  question_type: "multiple_choice" | "speed_choice" | "buzzer";
  text: string;
  media_type: "none" | "image" | "audio";
  media_url?: string | null;
  options?: string[] | null;
  correct_option_index?: number | null;
  correct_answer_text?: string | null;
  is_wager?: boolean;
}

export interface SurveyPublicQuestion {
  id: number;
  slug: string;
  prompt_for_bot: string;
  category: string;
}

export interface SurveyAnswer {
  survey_question_id: number;
  answer_text: string;
}

export interface SurveyPublicInfo {
  room_code: string;
  room_title: string;
  status: string;
  phase: string;
  questions: SurveyPublicQuestion[];
  existing_display_name: string | null;
  existing_answers: SurveyAnswer[];
}

export interface SurveySubmitResult {
  status: string;
  room_code: string;
  display_name: string;
  responses_count: number;
}

export interface MusicItem {
  track_name: string;
  artist: string;
  collection: string | null;
  preview_url: string | null;
  artwork_url: string | null;
  track_url: string | null;
}

export interface ImportReport {
  added: number;
  skipped: number;
  errors: string[];
}

export interface AppConfig {
  bot_username: string;
  frontend_base_url: string;
  admin_required: boolean;
}
