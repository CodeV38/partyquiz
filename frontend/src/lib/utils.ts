export function cn(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(" ");
}

export function formatScore(value: number): string {
  return new Intl.NumberFormat("ru-RU").format(value);
}

export function formatSeconds(ms: number): string {
  return String(Math.max(0, Math.ceil(ms / 1000)));
}

export function mediaUrl(url: string | null | undefined): string {
  if (!url) return "";
  if (url.startsWith("http://") || url.startsWith("https://") || url.startsWith("/")) return url;
  return `/${url}`;
}

export function plural(n: number, one: string, few: string, many: string): string {
  const mod10 = n % 10;
  const mod100 = n % 100;
  if (mod10 === 1 && mod100 !== 11) return one;
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return few;
  return many;
}

export const CATEGORY_LABELS: Record<string, string> = {
  movies: "Фильмы",
  cartoons: "Мультфильмы",
  series: "Сериалы",
  music: "Музыка",
  games: "Игры",
  general: "Общие знания",
  personal: "Личный раунд",
  player_questions: "Вопросы от игроков",
  custom: "Свои вопросы",
};

export function categoryLabel(category: string): string {
  return CATEGORY_LABELS[category] || category;
}

export const DIFFICULTY_LABELS: Record<string, string> = {
  easy: "Легко",
  medium: "Средне",
  hard: "Сложно",
};

export const QUESTION_TYPE_LABELS: Record<string, string> = {
  multiple_choice: "Выбор ответа",
  speed_choice: "На скорость",
  buzzer: "BUZZ",
};

export function getPlayerStorageKey(code: string): string {
  return `pq_player_${code.toUpperCase()}`;
}

export function getHostStorageKey(code: string): string {
  return `pq_host_${code.toUpperCase()}`;
}

export interface StoredPlayer {
  player_token: string;
  player_id: number;
  name: string;
}

export function readStoredPlayer(code: string): StoredPlayer | null {
  try {
    const raw = localStorage.getItem(getPlayerStorageKey(code));
    if (!raw) return null;
    const parsed = JSON.parse(raw) as StoredPlayer;
    if (!parsed.player_token) return null;
    return parsed;
  } catch {
    return null;
  }
}

export function saveStoredPlayer(code: string, player: StoredPlayer): void {
  localStorage.setItem(getPlayerStorageKey(code), JSON.stringify(player));
}

export function clearStoredPlayer(code: string): void {
  localStorage.removeItem(getPlayerStorageKey(code));
}

export function readHostToken(code: string): string {
  return localStorage.getItem(getHostStorageKey(code)) || "";
}

export function saveHostToken(code: string, token: string): void {
  localStorage.setItem(getHostStorageKey(code), token);
}
