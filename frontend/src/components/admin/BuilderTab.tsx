import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { motion } from "framer-motion";
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  ChevronRight,
  ClipboardList,
  Copy,
  Dices,
  ExternalLink,
  ListChecks,
  Plus,
  RefreshCw,
  Shuffle,
  Smartphone,
  Sparkles,
  Trash2,
  UserRound,
  Users,
} from "lucide-react";
import { api, ApiError } from "../../api";
import type { AppConfig, BankQuestion, RoomInfo } from "../../types";
import { Badge } from "../ui/Badge";
import { GlassCard } from "../ui/GlassCard";
import { QrCard } from "../ui/QrCard";
import { TvScreenButton } from "../TvScreenButton";
import { RemotePairing } from "../RemotePairing";
import { PlayerQuestionsReview } from "../PlayerQuestionsReview";
import { IMPORTED_PACK_SEARCH, ImportedPackShortcut } from "./ImportedPackShortcut";
import {
  CATEGORY_LABELS,
  DIFFICULTY_LABELS,
  QUESTION_TYPE_LABELS,
  categoryLabel,
  formatScore,
  readHostToken,
  saveHostToken,
} from "../../lib/utils";

const CATEGORY_OPTIONS = ["movies", "cartoons", "series", "music", "games", "general", "custom"];
const DIFFICULTY_OPTIONS = ["easy", "medium", "hard"];

export function BuilderTab() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const initialCode = (searchParams.get("room") || localStorage.getItem("pq_admin_room") || "").toUpperCase();
  const [roomCode, setRoomCode] = useState(initialCode);
  const [room, setRoom] = useState<RoomInfo | null>(null);
  const [config, setConfig] = useState<AppConfig | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [recoveringHost, setRecoveringHost] = useState(false);

  // Создание комнаты
  const [title, setTitle] = useState("Пятничный квиз");
  const [mode, setMode] = useState<"solo" | "team">("solo");
  const [allowSelf, setAllowSelf] = useState(false);
  const [creating, setCreating] = useState(false);
  const [lookupCode, setLookupCode] = useState("");

  // Случайный раунд
  const [rCategory, setRCategory] = useState("general");
  const [rDifficulty, setRDifficulty] = useState("");
  const [rType, setRType] = useState("");
  const [rCount, setRCount] = useState(5);
  const [rExcludePlayed, setRExcludePlayed] = useState(true);
  const [buildingRandom, setBuildingRandom] = useState(false);

  // Ручной раунд
  const [bankItems, setBankItems] = useState<BankQuestion[]>([]);
  const [bankLoading, setBankLoading] = useState(false);
  const [bankError, setBankError] = useState<string | null>(null);
  const [bankCategory, setBankCategory] = useState("");
  const [bankSearch, setBankSearch] = useState("");
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [buildingManual, setBuildingManual] = useState(false);

  // Личный раунд
  const [personalCount, setPersonalCount] = useState(10);
  const [generatingPersonal, setGeneratingPersonal] = useState(false);
  const [surveyCopied, setSurveyCopied] = useState(false);

  const loadRoom = useCallback(async (code: string) => {
    if (!code) return;
    setLoading(true);
    setError(null);
    try {
      const data = await api.getRoom(code);
      setRoom(data);
      localStorage.setItem("pq_admin_room", data.code);
    } catch (err) {
      setRoom(null);
      setError(err instanceof ApiError ? err.message : "Не удалось загрузить комнату");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    api.getConfig().then(setConfig).catch(() => undefined);
  }, []);

  useEffect(() => {
    if (roomCode) loadRoom(roomCode);
  }, [roomCode, loadRoom]);

  const loadBank = useCallback(async () => {
    setBankLoading(true);
    setBankError(null);
    try {
      const data = await api.listBank({
        limit: 100,
        sort: "newest",
        category: bankCategory || undefined,
        search: bankSearch.trim() || undefined,
      });
      setBankItems(data.items);
    } catch (err) {
      setBankError(err instanceof ApiError ? err.message : "Не удалось загрузить банк вопросов");
    } finally {
      setBankLoading(false);
    }
  }, [bankCategory, bankSearch]);

  useEffect(() => {
    const timer = window.setTimeout(loadBank, 250);
    return () => window.clearTimeout(timer);
  }, [loadBank]);

  const createRoom = async (event: FormEvent) => {
    event.preventDefault();
    setCreating(true);
    setError(null);
    try {
      const created = await api.createRoom({
        title: title.trim() || "PartyQuiz",
        mode,
        allow_self_answer: allowSelf,
      });
      localStorage.setItem(`pq_host_${created.room.code}`, created.host_token);
      localStorage.setItem("pq_admin_room", created.room.code);
      setRoom(created.room);
      setRoomCode(created.room.code);
      setSelectedIds([]);
      navigate(`/admin/builder?room=${created.room.code}`, { replace: true });
      setNotice("Комната создана! Теперь соберите вопросы.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось создать комнату");
    } finally {
      setCreating(false);
    }
  };

  const lookupRoom = (event: FormEvent) => {
    event.preventDefault();
    const code = lookupCode.trim().toUpperCase();
    if (!code) return;
    navigate(`/admin/builder?room=${code}`);
    setRoomCode(code);
  };

  const refreshRoom = async (code: string) => {
    const data = await api.getRoom(code);
    setRoom(data);
  };

  const buildRandom = async () => {
    if (!room) return;
    setBuildingRandom(true);
    setError(null);
    setNotice(null);
    try {
      const result = await api.buildRound(room.code, {
        category: rCategory || null,
        difficulty: rDifficulty || null,
        question_type: rType || null,
        count: rCount,
        exclude_played: rExcludePlayed,
      });
      setRoom(result.room);
      setNotice(`Раунд «${result.title}» добавлен: ${result.questions_count} вопросов.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось собрать раунд");
    } finally {
      setBuildingRandom(false);
    }
  };

  const toggleSelected = (id: number) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]));
  };

  const buildManual = async () => {
    if (!room || selectedIds.length === 0) return;
    setBuildingManual(true);
    setError(null);
    setNotice(null);
    try {
      const result = await api.buildRound(room.code, { question_bank_ids: selectedIds });
      setRoom(result.room);
      setSelectedIds([]);
      setNotice(`Раунд «${result.title}» собран вручную: ${result.questions_count} вопросов.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось собрать раунд");
    } finally {
      setBuildingManual(false);
    }
  };

  const generatePersonal = async () => {
    if (!room) return;
    setGeneratingPersonal(true);
    setError(null);
    setNotice(null);
    try {
      const result = await api.generatePersonal(room.code, { max_questions: personalCount });
      setRoom(result.room);
      setNotice(`Личный раунд готов: ${result.questions_count} вопросов.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось собрать личный раунд");
    } finally {
      setGeneratingPersonal(false);
    }
  };

  const hostToken = room ? readHostToken(room.code) : "";
  const playUrl = useMemo(() => (room ? `${window.location.origin}/play/${room.code}` : ""), [room]);
  const surveyUrl = useMemo(() => (room ? `${window.location.origin}/survey/${room.code}` : ""), [room]);
  const botUrl = room && config?.bot_username ? `https://t.me/${config.bot_username}?start=room_${room.code}` : "";

  const copySurveyLink = () => {
    if (!surveyUrl) return;
    const markCopied = () => {
      setSurveyCopied(true);
      window.setTimeout(() => setSurveyCopied(false), 2000);
    };
    if (navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(surveyUrl).then(markCopied).catch(() => {
        window.prompt("Скопируйте ссылку на веб-анкету:", surveyUrl);
      });
    } else {
      window.prompt("Скопируйте ссылку на веб-анкету:", surveyUrl);
    }
  };
  const totalQuestions = room?.rounds.reduce((sum, round) => sum + round.questions_count, 0) || 0;

  if (!room && !loading) {
    return (
      <div className="mx-auto w-full max-w-3xl space-y-5">
        <GlassCard glow className="p-6">
          <div className="mb-4 flex items-center gap-2 text-sm font-semibold text-cyan-200">
            <Plus className="h-4 w-4" /> Создать новую комнату
          </div>
          <form onSubmit={createRoom} className="grid gap-4 md:grid-cols-2">
            <label className="block md:col-span-2">
              <span className="mb-1.5 block text-xs font-medium text-slate-400">Название игры</span>
              <input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full rounded-xl border border-white/10 bg-slate-950/50 px-4 py-3 text-white outline-none focus:border-blue-400/60"
              />
            </label>
            <div>
              <span className="mb-1.5 block text-xs font-medium text-slate-400">Режим</span>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => setMode("solo")}
                  className={`rounded-xl border px-3 py-2.5 text-sm font-semibold ${mode === "solo" ? "border-blue-400/50 bg-blue-500/20 text-white" : "border-white/10 bg-white/5 text-slate-300"}`}
                >
                  Solo
                </button>
                <button
                  type="button"
                  onClick={() => setMode("team")}
                  className={`rounded-xl border px-3 py-2.5 text-sm font-semibold ${mode === "team" ? "border-blue-400/50 bg-blue-500/20 text-white" : "border-white/10 bg-white/5 text-slate-300"}`}
                >
                  Команды
                </button>
              </div>
            </div>
            <label className="flex items-center gap-3 rounded-xl border border-white/10 bg-white/5 px-3 py-2.5 text-sm text-slate-300">
              <input type="checkbox" checked={allowSelf} onChange={(e) => setAllowSelf(e.target.checked)} className="h-4 w-4 accent-blue-500" />
              Разрешить отвечать на свой вопрос
            </label>
            <div className="md:col-span-2 flex flex-wrap gap-2">
              <button
                type="submit"
                disabled={creating}
                className="rounded-xl bg-gradient-to-r from-blue-500 to-fuchsia-500 px-6 py-3 font-display text-sm font-bold text-white disabled:opacity-50"
              >
                {creating ? "Создаём..." : "Создать комнату"}
              </button>
            </div>
          </form>
          {error && <div className="mt-4 rounded-xl border border-rose-400/30 bg-rose-500/10 p-3 text-sm text-rose-100">{error}</div>}
        </GlassCard>

        <GlassCard className="p-6">
          <div className="mb-3 text-sm font-semibold text-slate-200">Открыть существующую комнату</div>
          <form onSubmit={lookupRoom} className="flex gap-2">
            <input
              value={lookupCode}
              onChange={(e) => setLookupCode(e.target.value.toUpperCase())}
              placeholder="ABC12"
              maxLength={12}
              className="min-w-0 flex-1 rounded-xl border border-white/10 bg-slate-950/50 px-4 py-3 font-display font-bold tracking-[0.25em] text-white outline-none"
            />
            <button type="submit" className="rounded-xl border border-white/10 bg-white/5 px-5 py-3 text-sm font-semibold text-slate-200">
              Открыть
            </button>
          </form>
        </GlassCard>
      </div>
    );
  }

  if (loading && !room) {
    return <div className="p-10 text-center text-slate-300">Загружаем комнату...</div>;
  }

  if (!room) {
    return (
      <div className="mx-auto max-w-xl">
        <GlassCard className="p-6 text-center">
          <AlertTriangle className="mx-auto h-8 w-8 text-rose-300" />
          <div className="mt-3 font-display text-lg font-bold text-white">Комната не найдена</div>
          <div className="mt-1 text-sm text-slate-300">{error}</div>
          <button
            type="button"
            onClick={() => {
              setRoomCode("");
              setRoom(null);
              localStorage.removeItem("pq_admin_room");
            }}
            className="mt-4 rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-sm font-semibold text-slate-200"
          >
            Выбрать другую комнату
          </button>
        </GlassCard>
      </div>
    );
  }

  return (
    <div className="mx-auto w-full max-w-7xl space-y-5">
      {(error || notice) && (
        <div
          className={`flex items-start gap-2 rounded-2xl border px-4 py-3 text-sm ${
            error ? "border-rose-400/30 bg-rose-500/10 text-rose-100" : "border-emerald-400/30 bg-emerald-500/10 text-emerald-100"
          }`}
        >
          {error ? <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" /> : <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />}
          <span className="flex-1">{error || notice}</span>
          <button
            type="button"
            onClick={() => {
              setError(null);
              setNotice(null);
            }}
            className="opacity-70"
          >
            ✕
          </button>
        </div>
      )}

      <div className="grid gap-5 xl:grid-cols-[1.15fr_0.85fr]">
        <div className="space-y-5">
          <GlassCard glow className="p-5">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="min-w-0">
                <Badge tone={room.status === "lobby" ? "green" : room.status === "playing" ? "amber" : "violet"}>
                  {room.status === "lobby" ? "Лобби" : room.status === "playing" ? "Игра идёт" : "Игра завершена"}
                </Badge>
                <h2 className="mt-2 font-display text-2xl font-extrabold text-white">{room.title}</h2>
                <div className="mt-1 flex flex-wrap items-center gap-2 text-sm text-slate-400">
                  <span>Код:</span>
                  <button
                    type="button"
                    onClick={() => navigator.clipboard?.writeText(room.code).catch(() => undefined)}
                    className="rounded-lg border border-white/10 bg-white/5 px-2 py-0.5 font-display font-bold tracking-[0.25em] text-cyan-200"
                    title="Скопировать код"
                  >
                    {room.code}
                  </button>
                  <span>· {room.mode === "team" ? "команды" : "solo"} · {room.players.length} игроков</span>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                <TvScreenButton
                  code={room.code}
                  className="flex items-center gap-2 rounded-xl border border-cyan-400/30 bg-cyan-400/10 px-3 py-2 text-sm font-semibold text-cyan-100 transition hover:bg-cyan-400/20"
                />
                <a
                  href={`/host/${room.code}`}
                  target="_blank"
                  rel="noreferrer"
                  className={`flex items-center gap-2 rounded-xl border px-3 py-2 text-sm font-semibold transition ${
                    hostToken
                      ? "border-fuchsia-400/30 bg-fuchsia-500/15 text-fuchsia-100 hover:bg-fuchsia-500/25"
                      : "border-white/10 bg-white/5 text-slate-400"
                  }`}
                  title={hostToken ? "Открыть пульт ведущего" : "Токен ведущего не найден в этом браузере"}
                >
                  <Smartphone className="h-4 w-4" /> Пульт ведущего <ExternalLink className="h-3 w-3" />
                </a>
              </div>
            </div>

            {!hostToken && (
              <div className="mt-3 rounded-xl border border-amber-400/25 bg-amber-500/10 px-3 py-2 text-xs text-amber-100">
                Токен ведущего не найден в этом браузере. Откройте комнату в том же браузере, где создавали её, или вставьте токен на странице пульта.
                {config?.admin_required && <button type="button" disabled={recoveringHost} onClick={async () => {
                  setRecoveringHost(true);
                  setError(null);
                  try {
                    const access = await api.recoverHostAccess(room.code);
                    saveHostToken(room.code, access.host_token);
                    setNotice("Доступ ведущего восстановлен");
                  } catch (err) {
                    setError(err instanceof Error ? err.message : "Не удалось восстановить доступ");
                  } finally {
                    setRecoveringHost(false);
                  }
                }} className="mt-2 block w-full rounded-xl border border-amber-300/30 bg-amber-400/10 px-3 py-2 text-sm font-semibold text-amber-100">
                  {recoveringHost ? "Восстанавливаем…" : "Восстановить доступ ведущего"}
                </button>}
              </div>
            )}
            {hostToken && (
              <div className="mt-4 flex flex-col gap-2">
                <RemotePairing code={room.code} token={hostToken} />
                <p className="-mt-2 text-xs text-slate-400">Закрытый QR-код только для ведущего.</p>
              </div>
            )}

            <div className="mt-5 grid gap-4 md:grid-cols-[1fr_auto]">
              <div className="grid grid-cols-3 gap-3">
                <Stat label="Раундов" value={room.rounds.length} />
                <Stat label="Вопросов" value={totalQuestions} />
                <Stat label="Игроков" value={room.players.length} />
              </div>
              <div className="flex items-center justify-center gap-3">
                <QrCard value={playUrl} label="Вход игроков" size={116} hint="Предложить вопросы" />
                {botUrl ? (
                  <QrCard value={botUrl} label="Анкета в боте" size={116} hint="Личный раунд" />
                ) : (
                  <div className="flex h-[174px] w-[142px] flex-col items-center justify-center rounded-2xl border border-dashed border-white/15 bg-white/5 p-2 text-center text-[11px] text-slate-400">
                    <span className="text-2xl">🤖</span>
                    <span className="mt-2">BOT_USERNAME не задан</span>
                  </div>
                )}
              </div>
            </div>

            {room.players.length > 0 && (
              <div className="mt-4">
                <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Игроки в лобби</div>
                <div className="flex flex-wrap gap-1.5">
                  {room.players.map((p) => (
                    <span key={p.id} className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-xs text-slate-200">
                      {p.team_name ? <Users className="h-3 w-3 text-cyan-300" /> : <UserRound className="h-3 w-3 text-slate-400" />}
                      {p.name}
                      {p.team_name ? ` · ${p.team_name}` : ""}
                      {p.telegram_linked && <span title="Telegram привязан">🔗</span>}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </GlassCard>

          {hostToken && room.status === "lobby" && (
            <PlayerQuestionsReview key={room.code} code={room.code} token={hostToken} onBuilt={setRoom} />
          )}

          <GlassCard className="p-5">
            <div className="mb-3 flex items-center justify-between">
              <div className="flex items-center gap-2 font-display text-base font-bold text-white">
                <ListChecks className="h-5 w-5 text-blue-300" /> Раунды комнаты
              </div>
              <button
                type="button"
                onClick={() => loadRoom(room.code)}
                className="flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/5 px-2.5 py-1.5 text-xs font-semibold text-slate-300"
              >
                <RefreshCw className="h-3.5 w-3.5" /> Обновить
              </button>
            </div>
            {room.rounds.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-white/15 p-5 text-center text-sm text-slate-400">
                В комнате ещё нет раундов. Соберите первый раунд справа или вручную из базы вопросов.
              </div>
            ) : (
              <div className="space-y-2">
                {room.rounds.map((round, index) => (
                  <motion.div
                    layout
                    key={round.id}
                    className="flex items-center gap-3 rounded-2xl border border-white/10 bg-white/5 px-4 py-3"
                  >
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-blue-500/15 font-display text-sm font-bold text-blue-200">
                      {index + 1}
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="truncate font-semibold text-white">{round.title}</div>
                      <div className="text-xs text-slate-400">
                        {categoryLabel(round.category)} · {round.questions_count} вопрос(ов)
                      </div>
                    </div>
                    <ChevronRight className="h-4 w-4 text-slate-500" />
                  </motion.div>
                ))}
              </div>
            )}
          </GlassCard>

          <GlassCard className="p-5">
            <div className="mb-3 flex items-center gap-2 font-display text-base font-bold text-white">
              <Sparkles className="h-5 w-5 text-yellow-300" /> Личный раунд из анкет
            </div>

            <div className="mb-4 grid gap-3 rounded-2xl border border-cyan-400/20 bg-cyan-400/5 p-3 sm:grid-cols-[auto_1fr] sm:items-center">
              <div className="flex justify-center">
                <QrCard value={surveyUrl} label="Веб-анкета" size={124} hint={room.code} className="!p-3" />
              </div>
              <div className="min-w-0">
                <div className="flex items-center gap-2 font-display text-sm font-bold text-white">
                  <ClipboardList className="h-4 w-4 text-cyan-300" /> Веб-анкета (без Telegram)
                </div>
                <p className="mt-1 text-xs leading-relaxed text-slate-400">
                  Игроки открывают ссылку или сканируют QR в браузере телефона и заполняют анкету — Telegram не нужен. Пока комната в лобби, ответы можно менять.
                </p>
                <div className="mt-2.5 flex flex-wrap items-center gap-2">
                  <code className="min-w-0 flex-1 truncate rounded-lg border border-white/10 bg-slate-950/50 px-2.5 py-2 text-[11px] text-cyan-100" title={surveyUrl}>
                    {surveyUrl}
                  </code>
                  <button
                    type="button"
                    onClick={copySurveyLink}
                    className="flex min-h-[38px] items-center gap-1.5 rounded-lg border border-cyan-400/30 bg-cyan-400/10 px-3 py-1.5 text-xs font-semibold text-cyan-100 transition hover:bg-cyan-400/20"
                  >
                    {surveyCopied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                    {surveyCopied ? "Скопировано" : "Скопировать ссылку"}
                  </button>
                  <a
                    href={surveyUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="flex min-h-[38px] items-center gap-1.5 rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-semibold text-slate-200 transition hover:bg-white/10"
                  >
                    Открыть <ExternalLink className="h-3 w-3" />
                  </a>
                </div>
              </div>
            </div>

            {room.survey_status.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-white/15 p-4 text-sm leading-relaxed text-slate-400">
                Пока нет заполненных анкет. Отправьте игрокам QR-код или ссылку на веб-анкету выше{config?.bot_username ? `, либо QR-код на Telegram-бота (@${config.bot_username})` : ""} — после заполнения здесь появятся участники.
              </div>
            ) : (
              <>
                <div className="mb-3 flex flex-wrap gap-2">
                  {room.survey_status.map((s) => (
                    <span key={s.display_name} className="inline-flex items-center gap-2 rounded-full border border-yellow-300/25 bg-yellow-300/10 px-3 py-1.5 text-xs text-yellow-100">
                      {s.display_name}
                      <span className="text-yellow-100/60">
                        {s.answered_count}/{s.total_questions}
                      </span>
                      {s.linked_player_id && <span title="Привязан к игроку">✅</span>}
                    </span>
                  ))}
                </div>
                <div className="flex flex-wrap items-end gap-3">
                  <label className="block">
                    <span className="mb-1 block text-xs text-slate-400">Сколько вопросов</span>
                    <input
                      type="number"
                      min={1}
                      max={50}
                      value={personalCount}
                      onChange={(e) => setPersonalCount(Math.max(1, Math.min(50, Number(e.target.value) || 1)))}
                      className="w-28 rounded-xl border border-white/10 bg-slate-950/50 px-3 py-2 text-sm text-white outline-none"
                    />
                  </label>
                  <button
                    type="button"
                    disabled={generatingPersonal}
                    onClick={generatePersonal}
                    className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-yellow-500 to-amber-500 px-4 py-2.5 text-sm font-bold text-slate-950 disabled:opacity-50"
                  >
                    <Sparkles className="h-4 w-4" />
                    {generatingPersonal ? "Собираем..." : "Сгенерировать личный раунд"}
                  </button>
                </div>
              </>
            )}
          </GlassCard>
        </div>

        <div className="space-y-5">
          <GlassCard className="p-5">
            <div className="mb-4 flex items-center gap-2 font-display text-base font-bold text-white">
              <Dices className="h-5 w-5 text-cyan-300" /> Случайный раунд
            </div>
            <div className="grid grid-cols-2 gap-3">
              <label className="block">
                <span className="mb-1 block text-xs text-slate-400">Категория</span>
                <select value={rCategory} onChange={(e) => setRCategory(e.target.value)} className="w-full rounded-xl border border-white/10 bg-slate-950/70 px-3 py-2.5 text-sm text-white outline-none">
                  <option value="">Любая</option>
                  {CATEGORY_OPTIONS.map((c) => (
                    <option key={c} value={c}>
                      {CATEGORY_LABELS[c] || c}
                    </option>
                  ))}
                </select>
              </label>
              <label className="block">
                <span className="mb-1 block text-xs text-slate-400">Сложность</span>
                <select value={rDifficulty} onChange={(e) => setRDifficulty(e.target.value)} className="w-full rounded-xl border border-white/10 bg-slate-950/70 px-3 py-2.5 text-sm text-white outline-none">
                  <option value="">Любая</option>
                  {DIFFICULTY_OPTIONS.map((d) => (
                    <option key={d} value={d}>
                      {DIFFICULTY_LABELS[d]}
                    </option>
                  ))}
                </select>
              </label>
              <label className="block">
                <span className="mb-1 block text-xs text-slate-400">Механика</span>
                <select value={rType} onChange={(e) => setRType(e.target.value)} className="w-full rounded-xl border border-white/10 bg-slate-950/70 px-3 py-2.5 text-sm text-white outline-none">
                  <option value="">Любая</option>
                  <option value="multiple_choice">Выбор ответа</option>
                  <option value="speed_choice">На скорость</option>
                  <option value="buzzer">BUZZ</option>
                </select>
              </label>
              <label className="block">
                <span className="mb-1 block text-xs text-slate-400">Количество</span>
                <input
                  type="number"
                  min={1}
                  max={50}
                  value={rCount}
                  onChange={(e) => setRCount(Math.max(1, Math.min(50, Number(e.target.value) || 1)))}
                  className="w-full rounded-xl border border-white/10 bg-slate-950/70 px-3 py-2.5 text-sm text-white outline-none"
                />
              </label>
            </div>
            <label className="mt-3 flex items-center gap-2 text-sm text-slate-300">
              <input type="checkbox" checked={rExcludePlayed} onChange={(e) => setRExcludePlayed(e.target.checked)} className="h-4 w-4 accent-cyan-500" />
              Только ещё не игравшие вопросы
            </label>
            <button
              type="button"
              disabled={buildingRandom}
              onClick={buildRandom}
              className="mt-4 flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-4 py-3 text-sm font-bold text-white transition hover:brightness-110 disabled:opacity-50"
            >
              <Shuffle className="h-4 w-4" />
              {buildingRandom ? "Собираем..." : "Собрать случайный раунд"}
            </button>
          </GlassCard>

          <GlassCard className="p-5">
            <div className="mb-3 flex items-center justify-between">
              <div className="flex items-center gap-2 font-display text-base font-bold text-white">
                <ListChecks className="h-5 w-5 text-violet-300" /> Ручной выбор
              </div>
              <Link to="/admin/bank" className="text-xs font-semibold text-cyan-300 hover:text-cyan-200">
                Открыть банк →
              </Link>
            </div>
            <div className="grid grid-cols-[1fr_auto] gap-2">
              <input
                value={bankSearch}
                onChange={(e) => setBankSearch(e.target.value)}
                placeholder="Поиск по вопросам..."
                className="min-w-0 rounded-xl border border-white/10 bg-slate-950/60 px-3 py-2 text-sm text-white outline-none focus:border-blue-400/50"
              />
              <select
                value={bankCategory}
                onChange={(e) => setBankCategory(e.target.value)}
                className="rounded-xl border border-white/10 bg-slate-950/70 px-2 py-2 text-sm text-white outline-none"
              >
                <option value="">Все</option>
                {CATEGORY_OPTIONS.map((c) => (
                  <option key={c} value={c}>
                    {CATEGORY_LABELS[c] || c}
                  </option>
                ))}
              </select>
            </div>
            {bankError && <div className="mt-3 rounded-xl border border-rose-400/30 bg-rose-500/10 p-3 text-xs text-rose-100">{bankError}</div>}
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <ImportedPackShortcut onClick={() => {setBankCategory(""); setBankSearch(IMPORTED_PACK_SEARCH);}} />
              {!!bankItems.length && <button type="button" onClick={() => setSelectedIds(bankItems.map(q => q.id))}
                className="rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs text-slate-200">Выбрать найденные ({bankItems.length})</button>}
            </div>
            <div className="scrollbar-thin mt-3 max-h-[420px] space-y-2 overflow-y-auto pr-1">
              {bankLoading && <div className="p-4 text-center text-sm text-slate-400">Загружаем вопросы...</div>}
              {!bankLoading && bankItems.length === 0 && <div className="p-4 text-center text-sm text-slate-400">Ничего не найдено</div>}
              {bankItems.map((q) => {
                const checked = selectedIds.includes(q.id);
                return (
                  <button
                    key={q.id}
                    type="button"
                    onClick={() => toggleSelected(q.id)}
                    className={`flex w-full items-start gap-3 rounded-xl border p-3 text-left transition ${
                      checked ? "border-cyan-400/50 bg-cyan-400/10" : "border-white/10 bg-white/5 hover:bg-white/10"
                    }`}
                  >
                    <span className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-md border ${checked ? "border-cyan-300 bg-cyan-400 text-slate-950" : "border-white/20"}`}>
                      {checked && <CheckCircle2 className="h-4 w-4" />}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-medium leading-snug text-slate-100">{q.text}</span>
                      <span className="mt-1 flex flex-wrap gap-1.5 text-[11px] text-slate-400">
                        <span>{categoryLabel(q.category)}</span>
                        <span>· {DIFFICULTY_LABELS[q.difficulty]}</span>
                        <span>· {QUESTION_TYPE_LABELS[q.question_type]}</span>
                        {q.is_wager && (
                          <span className="rounded-full border border-amber-300/30 bg-amber-400/15 px-1.5 py-0.5 font-semibold text-amber-100">
                            Ва-банк
                          </span>
                        )}
                        {q.times_played > 0 && <span>· играли {q.times_played} раз</span>}
                      </span>
                    </span>
                  </button>
                );
              })}
            </div>
            <button
              type="button"
              disabled={buildingManual || selectedIds.length === 0}
              onClick={buildManual}
              className="mt-4 flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-violet-500 to-fuchsia-500 px-4 py-3 text-sm font-bold text-white disabled:cursor-not-allowed disabled:opacity-45"
            >
              <ListChecks className="h-4 w-4" />
              {buildingManual ? "Собираем..." : `Собрать раунд из выбранных (${selectedIds.length})`}
            </button>
          </GlassCard>
        </div>
      </div>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="rounded-2xl border border-white/10 bg-white/5 p-3 text-center">
      <div className="font-display text-2xl font-bold text-white">{value}</div>
      <div className="mt-0.5 text-[11px] text-slate-400">{label}</div>
    </div>
  );
}
