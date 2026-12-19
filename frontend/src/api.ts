import type {
  AppConfig,
  BankList,
  BankQuestion,
  BankQuestionInput,
  BindInfo,
  ImportReport,
  MusicItem,
  PlayerJoined,
  PlayerQuestion,
  RoomCreated,
  RoomInfo,
  SurveyPublicInfo,
  SurveySubmitResult,
} from "./types";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status = 0) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function getAdminToken(): string {
  return localStorage.getItem("pq_admin_token") || "";
}

export function setAdminToken(token: string): void {
  if (token) localStorage.setItem("pq_admin_token", token);
  else localStorage.removeItem("pq_admin_token");
}

async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers || {});
  const adminToken = getAdminToken();
  if (adminToken && !headers.has("X-Admin-Token")) {
    headers.set("X-Admin-Token", adminToken);
  }
  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }
  let response: Response;
  try {
    response = await fetch(path, { ...options, headers });
  } catch {
    throw new ApiError("Не удалось связаться с сервером. Проверьте, что backend запущен.", 0);
  }
  if (!response.ok) {
    let message = `Ошибка запроса (${response.status})`;
    try {
      const data = await response.json();
      if (typeof data?.detail === "string") message = data.detail;
      else if (Array.isArray(data?.detail)) {
        message = data.detail
          .map((item: { msg?: string }) => item?.msg || "Некорректные данные")
          .join("; ");
      }
    } catch {
      // ignore non-json error
    }
    if (response.status === 401 && message === "Требуется токен администратора") {
      message = "Нужен токен администратора (ADMIN_TOKEN).";
    }
    throw new ApiError(message, response.status);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const api = {
  rehearse: () => apiFetch<RoomCreated>("/api/rooms", {
    method: "POST", body: JSON.stringify({ rehearsal: true }),
  }),
  issueRemote: (code: string, token: string) => apiFetch<{ ticket: string }>(`/api/rooms/${code}/remote`, {
    method: "POST", headers: { "X-Host-Token": token },
  }),
  claimRemote: (code: string, ticket: string) => apiFetch<{ host_token: string }>(`/api/rooms/${code}/remote/claim`, {
    method: "POST", body: JSON.stringify({ ticket }),
  }),
  recoverHostAccess: (code: string) => apiFetch<{ host_token: string }>(`/api/rooms/${code}/host-access`, { method: "POST" }),
  getConfig: () => apiFetch<AppConfig>("/api/config"),

  myPlayerQuestions: (code: string, token: string) =>
    apiFetch<PlayerQuestion[]>(`/api/rooms/${code}/player-questions/mine`, { headers: { "X-Player-Token": token } }),

  proposePlayerQuestion: (code: string, token: string, payload: { text: string; correct_answer_text: string }) =>
    apiFetch<PlayerQuestion>(`/api/rooms/${code}/player-questions`, {
      method: "POST", headers: { "X-Player-Token": token }, body: JSON.stringify(payload),
    }),

  playerQuestions: (code: string, token: string) =>
    apiFetch<PlayerQuestion[]>(`/api/rooms/${code}/player-questions`, { headers: { "X-Host-Token": token } }),

  buildPlayerRound: (code: string, token: string, questionIds: number[]) =>
    apiFetch<{ questions_count: number; room: RoomInfo }>(`/api/rooms/${code}/player-questions/build`, {
      method: "POST", headers: { "X-Host-Token": token }, body: JSON.stringify({ question_ids: questionIds }),
    }),

  createRoom: (payload: { title: string; mode: "solo" | "team"; allow_self_answer: boolean }) =>
    apiFetch<RoomCreated>("/api/rooms", { method: "POST", body: JSON.stringify(payload) }),

  getRoom: (code: string) => apiFetch<RoomInfo>(`/api/rooms/${encodeURIComponent(code)}`),

  joinRoom: (
    code: string,
    payload: { name: string; team_name?: string | null; bind_token?: string | null },
  ) =>
    apiFetch<PlayerJoined>(`/api/rooms/${encodeURIComponent(code)}/players`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  bindPlayer: (code: string, payload: { bind_token: string; player_token: string }) =>
    apiFetch<unknown>(`/api/rooms/${encodeURIComponent(code)}/bind`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getBindInfo: (code: string, token: string) =>
    apiFetch<BindInfo>(`/api/rooms/${encodeURIComponent(code)}/bind/${encodeURIComponent(token)}`),

  getSurvey: (code: string, clientId?: string) => {
    const query = clientId ? `?client_id=${encodeURIComponent(clientId)}` : "";
    return apiFetch<SurveyPublicInfo>(`/api/rooms/${encodeURIComponent(code)}/survey${query}`);
  },

  submitSurvey: (
    code: string,
    payload: {
      client_id: string;
      display_name: string;
      answers: { survey_question_id: number; answer_text: string }[];
    },
  ) =>
    apiFetch<SurveySubmitResult>(`/api/rooms/${encodeURIComponent(code)}/survey`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  buildRound: (
    code: string,
    payload: {
      question_bank_ids?: number[];
      category?: string | null;
      difficulty?: string | null;
      question_type?: string | null;
      count?: number;
      exclude_played?: boolean;
      title?: string | null;
    },
  ) =>
    apiFetch<{ round_id: number; title: string; questions_count: number; room: RoomInfo }>(
      `/api/rooms/${encodeURIComponent(code)}/rounds/build`,
      { method: "POST", body: JSON.stringify(payload) },
    ),

  generatePersonal: (code: string, payload: { max_questions: number; title?: string }) =>
    apiFetch<{ round_id: number; title: string; questions_count: number; room: RoomInfo }>(
      `/api/rooms/${encodeURIComponent(code)}/rounds/generate-personal`,
      { method: "POST", body: JSON.stringify(payload) },
    ),

  listBank: (params: Record<string, string | number | boolean | undefined>) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== "" && value !== false) query.set(key, String(value));
    });
    const suffix = query.toString() ? `?${query.toString()}` : "";
    return apiFetch<BankList>(`/api/bank/questions${suffix}`);
  },

  createBankQuestion: (payload: BankQuestionInput) =>
    apiFetch<BankQuestion>("/api/bank/questions", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateBankQuestion: (id: number, payload: Partial<BankQuestionInput>) =>
    apiFetch<BankQuestion>(`/api/bank/questions/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteBankQuestion: (id: number) =>
    apiFetch<void>(`/api/bank/questions/${id}`, { method: "DELETE" }),

  uploadMedia: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return apiFetch<{ url: string; filename: string; size: number; mime_type: string }>("/api/bank/media", {
      method: "POST",
      body: form,
    });
  },

  importJson: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return apiFetch<ImportReport>("/api/bank/import/json", { method: "POST", body: form });
  },

  importCsv: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return apiFetch<ImportReport>("/api/bank/import/csv", { method: "POST", body: form });
  },

  importSiq: (file: File, category: string, difficulty: string) => {
    const form = new FormData();
    form.append("file", file);
    form.append("category", category);
    form.append("difficulty", difficulty);
    return apiFetch<ImportReport>("/api/bank/import/siq", { method: "POST", body: form });
  },

  musicSearch: (q: string) =>
    apiFetch<{ items: MusicItem[] }>(`/api/bank/music-search?q=${encodeURIComponent(q)}`),

  generateAi: (payload: { topic: string; difficulty: string; category: string; count: number }) =>
    apiFetch<{ items: BankQuestionInput[]; source: string }>("/api/bank/generate-ai", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
