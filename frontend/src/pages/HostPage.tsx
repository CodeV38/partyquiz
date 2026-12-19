import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { RemotePairing } from "../components/RemotePairing";
import { PlayerQuestionsReview } from "../components/PlayerQuestionsReview";
import { TvScreenButton } from "../components/TvScreenButton";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { motion } from "framer-motion";
import {
  AlertTriangle,
  ArrowLeft,
  Check,
  ChevronRight,
  Coins,
  Crown,
  Gamepad2,
  KeyRound,
  Pause,
  Play,
  RotateCcw,
  SkipForward,
  Square,
  Wifi,
  WifiOff,
  X,
  Zap,
} from "lucide-react";
import { useGameSocket } from "../hooks/useGameSocket";
import { AwardsList } from "../components/ui/AwardsList";
import { Badge } from "../components/ui/Badge";
import { GlassCard } from "../components/ui/GlassCard";
import { Leaderboard } from "../components/ui/Leaderboard";
import { QrCard } from "../components/ui/QrCard";
import { Podium } from "../components/ui/Podium";
import { TimerBar } from "../components/ui/TimerBar";
import { categoryLabel, cn, formatScore, readHostToken, saveHostToken } from "../lib/utils";

export function HostPage() {
  const { roomCode: rawCode } = useParams();
  const roomCode = (rawCode || "").toUpperCase();
  const location = useLocation();
  const navigate = useNavigate();
  const queryToken = useMemo(() => new URLSearchParams(location.search).get("token"), [location.search]);
  // QR строится от текущего адреса страницы, чтобы работать по локальному Wi-Fi без пересборки.
  const playUrl = useMemo(() => `${window.location.origin}/play/${roomCode}`, [roomCode]);
  const ticket = new URLSearchParams(location.hash.slice(1)).get("pair");
  const claimed = useRef("");
  const [hostToken, setHostToken] = useState<string>(() => ticket ? "" : queryToken || readHostToken(roomCode));
  const [tokenInput, setTokenInput] = useState("");
  const [pending, setPending] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    if (ticket && claimed.current !== ticket) {
      claimed.current = ticket;
      api.claimRemote(roomCode, ticket).then(({ host_token }) => {
        saveHostToken(roomCode, host_token);
        setHostToken(host_token);
      }).catch((err) => setActionError(err.message))
        .finally(() => navigate(`/host/${roomCode}`, { replace: true }));
    }
    if (queryToken && roomCode) {
      saveHostToken(roomCode, queryToken);
      setHostToken(queryToken);
      navigate(`/host/${roomCode}`, { replace: true });
    }
  }, [ticket, queryToken, roomCode, navigate]);

  const { state, status, lastError, send, clearError } = useGameSocket({
    roomCode: roomCode || undefined,
    role: "host",
    token: hostToken || undefined,
    enabled: Boolean(roomCode && hostToken),
  });

  useEffect(() => {
    setPending(false);
  }, [state?.version, lastError]);

  const action = (payload: Record<string, unknown>) => {
    if (pending || status !== "open") return;
    setPending(true);
    setActionError(null);
    const ok = send(payload);
    if (!ok) {
      setPending(false);
      return;
    }
    window.setTimeout(() => setPending(false), 1200);
  };

  const saveToken = () => {
    const token = tokenInput.trim();
    if (!token) return;
    saveHostToken(roomCode, token);
    setHostToken(token);
  };

  if (ticket) return <main className="p-8 text-center">Подключаем телефон…</main>;
  if (!hostToken) {
    return (
      <main className="mx-auto flex min-h-[100dvh] w-full max-w-md flex-col justify-center px-4 py-8">
        <GlassCard glow className="p-6">
          <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-cyan-200">
            <KeyRound className="h-4 w-4" /> Пульт ведущего
          </div>
          <h1 className="font-display text-2xl font-extrabold text-white">Комната {roomCode}</h1>
          <p className="mt-2 text-sm leading-relaxed text-slate-300">
            Чтобы управлять игрой, нужен токен ведущего. Он выдаётся при создании комнаты и хранится в браузере, где вы её создавали.
          </p>
          {actionError && <p role="alert" className="mt-3 text-amber-200">{actionError}</p>}
          <input
            value={tokenInput}
            onChange={(e) => setTokenInput(e.target.value)}
            placeholder="Вставьте host_token"
            className="mt-4 w-full rounded-xl border border-white/10 bg-slate-950/50 px-4 py-3 text-sm text-white outline-none focus:border-blue-400/60 focus:ring-2 focus:ring-blue-400/20"
          />
          <button
            type="button"
            onClick={saveToken}
            disabled={!tokenInput.trim()}
            className="mt-3 w-full rounded-xl bg-gradient-to-r from-blue-500 to-fuchsia-500 px-4 py-3 font-display text-sm font-bold text-white disabled:opacity-50"
          >
            Войти в пульт
          </button>
          <button
            type="button"
            onClick={() => navigate(`/admin/builder?room=${roomCode}`)}
            className="mt-3 flex w-full items-center justify-center gap-2 rounded-xl border border-white/10 bg-white/5 px-4 py-3 text-sm font-semibold text-slate-300"
          >
            <ArrowLeft className="h-4 w-4" /> В админку
          </button>
        </GlassCard>
      </main>
    );
  }

  if (!state) {
    return (
      <main className="mx-auto flex min-h-[100dvh] w-full max-w-md flex-col items-center justify-center px-4 text-center">
        <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-500/15">
          <Gamepad2 className="h-7 w-7 animate-pulse text-blue-300" />
        </div>
        <h1 className="mt-4 font-display text-xl font-bold text-white">
          {status === "error" ? "Нет доступа к пульту" : "Подключаемся к комнате..."}
        </h1>
        {(lastError || status === "error") && (
          <>
            <p className="mt-2 text-sm text-slate-300">{lastError || "Проверьте токен ведущего"}</p>
            <button
              type="button"
              onClick={() => {
                localStorage.removeItem(`pq_host_${roomCode}`);
                setHostToken("");
              }}
              className="mt-4 rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-sm font-semibold text-slate-200"
            >
              Ввести другой токен
            </button>
          </>
        )}
      </main>
    );
  }

  const phase = state.phase;
  const question = state.question;
  const totalMs = (question?.time_limit_sec || 0) * 1000;
  const isBuzzer = question?.question_type === "buzzer";
  const showCorrect = phase === "REVEAL" || phase === "BUZZER_LOCKED";
  const answeredNames = state.players.filter((p) => state.answered_player_ids.includes(p.id));
  const errorText = actionError || lastError;
  const isHostAction = (type: string) => action({ type });

  return (
    <main className="mx-auto flex min-h-[100dvh] w-full max-w-md flex-col overflow-x-hidden px-3 pb-6 pt-3">
      <header className="flex items-center justify-between gap-2 pb-3">
        <button
          type="button"
          onClick={() => navigate(`/admin/builder?room=${roomCode}`)}
          className="flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs font-semibold text-slate-300"
        >
          <ArrowLeft className="h-4 w-4" /> Админка
        </button>
        <div className="min-w-0 text-center">
          <div className="truncate font-display text-sm font-bold text-white">{state.title}</div>
          <div className="text-[11px] text-slate-400">Пульт ведущего · {roomCode}</div>
        </div>
        <div
          className={cn(
            "flex items-center gap-1.5 rounded-xl border px-2.5 py-2 text-[11px] font-semibold",
            status === "open"
              ? "border-emerald-400/25 bg-emerald-400/10 text-emerald-200"
              : "border-amber-400/25 bg-amber-400/10 text-amber-200",
          )}
        >
          {status === "open" ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
          {status === "open" ? "OK" : "..."}
        </div>
      </header>

      <div className="mb-3 flex items-center justify-between gap-2">
        <Badge tone={phase === "PAUSED" ? "amber" : phase === "REVEAL" ? "green" : "violet"}>
          {phaseLabel(phase)}
        </Badge>
        <div className="flex items-center gap-2">
          <TvScreenButton
            code={roomCode}
            className="flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-semibold text-slate-300"
          />
          {state.status === "playing" && phase !== "FINISHED" && (
            <button
              type="button"
              onClick={() => {
                if (window.confirm("Завершить игру досрочно и показать финал?")) isHostAction("host_finish");
              }}
              className="rounded-xl border border-rose-400/20 bg-rose-500/10 px-3 py-1.5 text-xs font-semibold text-rose-200"
            >
              Завершить
            </button>
          )}
        </div>
      </div>

      {phase === "LOBBY" && <RemotePairing code={roomCode} token={hostToken} />}
      {phase === "LOBBY" && !state.rehearsal && <div className="mb-3"><PlayerQuestionsReview key={roomCode} code={roomCode} token={hostToken} /></div>}
      {phase === "LOBBY" && (
        <GlassCard glow className="flex flex-1 flex-col justify-between p-5">
          <div>
            <h1 className="font-display text-2xl font-extrabold text-white">{state.rehearsal ? "Пробный раунд" : "Лобби открыто"}</h1>
            {state.rehearsal ? <p className="mt-3 text-sm leading-relaxed text-cyan-100">
              Откройте «Экран» для показа на ТВ и включите звук. Боты ответят сами. На BUZZ решите, засчитать ли ответ. В конце попробуйте «Ва-банк».
            </p> : <>
            <p className="mt-2 text-sm leading-relaxed text-slate-300">
              Покажите экран друзьям. Игроки сканируют QR-код или вводят код{" "}
              <span className="font-display font-bold tracking-widest text-cyan-200">{roomCode}</span>.
            </p>
            <div className="mt-4 flex justify-center">
              <QrCard value={playUrl} label="Войти в игру" hint="После входа можно предложить свои вопросы" size={168} />
            </div>
            </>}
            <div className="mt-4 grid grid-cols-3 gap-2 text-center">
              <div className="rounded-2xl border border-white/10 bg-white/5 p-3">
                <div className="font-display text-2xl font-bold text-white">{state.rounds.length}</div>
                <div className="text-[11px] text-slate-400">Раунды</div>
              </div>
              <div className="rounded-2xl border border-white/10 bg-white/5 p-3">
                <div className="font-display text-2xl font-bold text-white">
                  {state.rounds.reduce((sum, r) => sum + r.questions_count, 0)}
                </div>
                <div className="text-[11px] text-slate-400">Вопросы</div>
              </div>
              <div className="rounded-2xl border border-white/10 bg-white/5 p-3">
                <div className="font-display text-2xl font-bold text-white">{state.players.length}</div>
                <div className="text-[11px] text-slate-400">Игроки</div>
              </div>
            </div>
            <div className="mt-4 flex flex-wrap gap-1.5">
              {state.players.map((p) => (
                <span key={p.id} className="rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-xs text-slate-200">
                  {p.name}
                  {p.team_name ? ` · ${p.team_name}` : ""}
                </span>
              ))}
              {state.players.length === 0 && (
                <span className="text-xs text-slate-400">Пока никто не подключился — подождите немного.</span>
              )}
            </div>
            {state.rounds.length === 0 && (
              <div className="mt-4 rounded-2xl border border-amber-400/30 bg-amber-500/10 p-3 text-sm text-amber-100">
                В комнате пока нет вопросов. Соберите раунд в админке.
              </div>
            )}
          </div>
          <div className="mt-6 space-y-2">
            <button
              type="button"
              disabled={pending || state.rounds.length === 0}
              onClick={() => isHostAction("host_start_game")}
              className="flex w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-blue-500 to-fuchsia-500 px-5 py-4 font-display text-base font-bold text-white shadow-[0_0_35px_rgba(99,102,241,0.35)] transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Play className="h-5 w-5" /> Начать игру
            </button>
            <button
              type="button"
              onClick={() => navigate(`/admin/builder?room=${roomCode}`)}
              className="flex w-full items-center justify-center gap-2 rounded-2xl border border-white/10 bg-white/5 px-5 py-3 text-sm font-semibold text-slate-300"
            >
              Собрать вопросы в админке
            </button>
          </div>
        </GlassCard>
      )}

      {phase === "QUESTION_PREVIEW" && question && (
        <div className="flex flex-1 flex-col gap-3">
          <GlassCard className="p-5">
            <div className="text-xs font-semibold uppercase tracking-widest text-slate-400">
              {question.round_title || categoryLabel(question.round_category || "")} · вопрос {question.number} из {question.total}
            </div>
            {question.is_personal && (
              <div className="gold-violet mt-3 rounded-xl border px-3 py-2 text-xs font-semibold text-yellow-100">
                ✨ Личный раунд · герой: {question.target_display_name}
              </div>
            )}
            <h1 className="mt-3 font-display text-2xl font-bold leading-snug text-white [overflow-wrap:anywhere]">{question.text || "—"}</h1>
            {question.question_type === "buzzer" && (
              <div className="mt-3 inline-flex items-center gap-1.5 rounded-full border border-fuchsia-300/30 bg-fuchsia-500/15 px-3 py-1 text-xs font-semibold text-fuchsia-100">
                <Zap className="h-3.5 w-3.5" /> BUZZ · {question.points} баллов
              </div>
            )}
            {question.is_wager && (
              <div className="mt-3 space-y-2 rounded-2xl border border-amber-300/30 bg-amber-400/10 p-3">
                <div className="flex items-center gap-2 text-sm font-bold text-amber-100">
                  <Coins className="h-4 w-4" /> Ва-банк · финальная ставка
                </div>
                <p className="text-xs leading-relaxed text-amber-50/80">
                  Игроки пока видят только тему и делают ставки. Верный ответ прибавит ставку к счёту, неверный — вычтет её.
                </p>
                <div className="flex items-center justify-between gap-2 text-xs font-semibold text-amber-100">
                  <span>Ставки сделали</span>
                  <span className="font-display text-sm">
                    {state.wager.submitted_count} / {state.wager.total}
                  </span>
                </div>
                <div className="h-1.5 overflow-hidden rounded-full bg-white/10">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-amber-400 to-orange-500 transition-all"
                    style={{
                      width: `${state.wager.total > 0 ? Math.min(100, (state.wager.submitted_count / state.wager.total) * 100) : 0}%`,
                    }}
                  />
                </div>
              </div>
            )}
          </GlassCard>
          <div className="mt-auto space-y-2">
            <button
              type="button"
              disabled={pending}
              onClick={() => isHostAction("host_show_question")}
              className="flex w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-cyan-500 to-blue-600 px-5 py-4 font-display text-base font-bold text-white shadow-[0_0_30px_rgba(59,130,246,0.35)] transition hover:brightness-110 disabled:opacity-50"
            >
              <Play className="h-5 w-5" /> Запустить вопрос
            </button>
            <button
              type="button"
              disabled={pending}
              onClick={() => isHostAction("host_reveal")}
              className="w-full rounded-xl border border-white/10 bg-white/5 px-4 py-2.5 text-xs font-semibold text-slate-400"
            >
              Показать ответ сразу
            </button>
          </div>
        </div>
      )}

      {(phase === "ANSWERING" || phase === "BUZZER_LOCKED") && question && (
        <div className="flex flex-1 flex-col gap-3">
          <GlassCard className="p-4">
            <TimerBar
              timerKey={`${question.instance_id}-${phase}`}
              remainingMs={state.timer.remaining_ms}
              totalMs={totalMs}
              frozen={state.timer.frozen}
            />
          </GlassCard>

          {phase === "BUZZER_LOCKED" ? (
            <GlassCard className="border-fuchsia-300/30 bg-fuchsia-500/10 p-5 text-center">
              <div className="text-sm font-semibold uppercase tracking-widest text-fuchsia-200">BUZZ!</div>
              <div className="mt-2 font-display text-4xl font-extrabold text-white">{state.buzzer.winner_name}</div>
              <div className="mt-1 text-sm text-slate-300">
                {state.rehearsal && state.buzzer.winner_name?.startsWith("Бот · ")
                  ? "Потренируйтесь выносить вердикт. Нажмите «Неверно», чтобы передать ход."
                  : "Отвечает вслух. Засчитать ответ?"}
              </div>
              {showCorrect && (
                <div className="mt-4 rounded-2xl border border-emerald-300/25 bg-emerald-500/10 p-3 text-left">
                  <div className="text-[11px] font-semibold uppercase tracking-wide text-emerald-200">Правильный ответ (виден только ведущему)</div>
                  <div className="mt-1 font-semibold text-white">
                    {question.question_type === "buzzer"
                      ? question.correct_answer_text || "—"
                      : question.options?.[question.correct_option_index ?? -1] || "—"}
                  </div>
                </div>
              )}
              <div className="mt-5 grid grid-cols-2 gap-3">
                <button
                  type="button"
                  disabled={pending}
                  onClick={() => action({ type: "host_judge_buzzer", correct: true })}
                  className="flex items-center justify-center gap-2 rounded-2xl bg-emerald-500 px-4 py-4 font-display text-base font-bold text-white shadow-[0_0_30px_rgba(16,185,129,0.35)] transition hover:brightness-110 disabled:opacity-50"
                >
                  <Check className="h-5 w-5" /> Верно
                </button>
                <button
                  type="button"
                  disabled={pending}
                  onClick={() => action({ type: "host_judge_buzzer", correct: false })}
                  className="flex items-center justify-center gap-2 rounded-2xl border border-rose-400/40 bg-rose-500/20 px-4 py-4 font-display text-base font-bold text-rose-100 transition hover:bg-rose-500/30 disabled:opacity-50"
                >
                  <X className="h-5 w-5" /> Неверно
                </button>
              </div>
            </GlassCard>
          ) : (
            <>
              <GlassCard className="p-5">
                <div className="flex items-center justify-between">
                  <div>
                    <div className="text-xs font-semibold uppercase tracking-widest text-slate-400">
                      {question.round_title || categoryLabel(question.round_category || "")} · вопрос {question.number} из {question.total}
                    </div>
                    <div className="mt-2 font-display text-3xl font-bold text-white">
                      {state.answered_count}
                      <span className="text-lg text-slate-400"> / {state.total_eligible}</span>
                    </div>
                    <div className="text-sm text-slate-400">ответили</div>
                  </div>
                  <div className="text-right">
                    <div className="font-display text-xl font-bold text-cyan-200">{question.points}</div>
                    <div className="text-xs text-slate-400">{question.question_type === "speed_choice" ? "баллов + бонус" : "баллов"}</div>
                  </div>
                </div>
                {question.question_type === "buzzer" && (
                  <div className="mt-3 flex items-center gap-2 rounded-xl border border-fuchsia-300/25 bg-fuchsia-500/10 px-3 py-2 text-sm text-fuchsia-100">
                    <Zap className="h-4 w-4" /> Ждём, кто первым нажмёт BUZZ...
                  </div>
                )}
                {question.is_wager && (
                  <div className="mt-3 flex items-center gap-2 rounded-xl border border-amber-300/25 bg-amber-400/10 px-3 py-2 text-sm text-amber-100">
                    <Coins className="h-4 w-4" /> Ва-банк: ставки сделали {state.wager.submitted_count} из {state.wager.total}
                  </div>
                )}
                {answeredNames.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {answeredNames.slice(0, 12).map((p) => (
                      <span key={p.id} className="rounded-full border border-emerald-300/25 bg-emerald-400/10 px-2.5 py-1 text-xs font-medium text-emerald-100">
                        {p.name}
                      </span>
                    ))}
                  </div>
                )}
                <div className="mt-4 line-clamp-3 text-sm leading-snug text-slate-300">{question.text}</div>
              </GlassCard>
              <div className="mt-auto grid grid-cols-[1fr_auto] gap-2">
                <button
                  type="button"
                  disabled={pending}
                  onClick={() => isHostAction("host_reveal")}
                  className="flex items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-amber-500 to-orange-500 px-5 py-4 font-display text-base font-bold text-white shadow-[0_0_30px_rgba(245,158,11,0.3)] transition hover:brightness-110 disabled:opacity-50"
                >
                  <SkipForward className="h-5 w-5" /> Открыть ответ
                </button>
                <button
                  type="button"
                  disabled={pending}
                  onClick={() => isHostAction("host_pause")}
                  className="flex items-center justify-center rounded-2xl border border-white/10 bg-white/5 px-4 text-slate-300"
                  aria-label="Пауза"
                >
                  <Pause className="h-5 w-5" />
                </button>
              </div>
            </>
          )}
        </div>
      )}

      {phase === "REVEAL" && question && (
        <div className="flex flex-1 flex-col gap-3">
          <GlassCard className="border-emerald-300/25 bg-emerald-500/8 p-5">
            <div className="text-xs font-semibold uppercase tracking-widest text-emerald-200">Правильный ответ</div>
            <div className="mt-2 font-display text-2xl font-bold leading-snug text-white [overflow-wrap:anywhere]">
              {question.question_type === "buzzer"
                ? question.correct_answer_text || "—"
                : `${question.options?.[question.correct_option_index ?? -1] || "—"}`}
            </div>
            {question.question_type !== "buzzer" && question.correct_option_index !== null && (
              <div className="mt-1 text-sm text-slate-400">
                Вариант {["A", "B", "C", "D"][question.correct_option_index]}
              </div>
            )}
          </GlassCard>
          {state.results && state.results.length > 0 && (
            <GlassCard className="p-4">
              <div className="mb-2 text-xs font-semibold uppercase tracking-widest text-slate-400">Ответы игроков</div>
              <div className="space-y-1.5">
                {state.results.map((r) => (
                  <div key={`${r.player_id}-${r.team_id ?? 0}`} className="flex items-center justify-between gap-2 text-sm">
                    <span className="min-w-0 flex-1 truncate text-slate-200">
                      {r.team_name ? `${r.team_name} · ` : ""}
                      {r.player_name}
                      {r.selected_option_index !== null && (
                        <span className="text-slate-500"> · {["A", "B", "C", "D"][r.selected_option_index]}</span>
                      )}
                      {r.wager_amount !== null && (
                        <span className="text-amber-200/80"> · ставка {formatScore(r.wager_amount)}</span>
                      )}
                    </span>
                    <span
                      className={cn(
                        "shrink-0 font-display text-sm font-bold",
                        r.points_awarded > 0 ? "text-emerald-300" : r.points_awarded < 0 ? "text-rose-300" : "text-slate-500",
                      )}
                    >
                      {r.points_awarded > 0
                        ? `+${formatScore(r.points_awarded)}`
                        : r.points_awarded < 0
                          ? `−${formatScore(Math.abs(r.points_awarded))}`
                          : "0"}
                    </span>
                  </div>
                ))}
              </div>
            </GlassCard>
          )}
          <div className="mt-auto">
            <button
              type="button"
              disabled={pending}
              onClick={() => isHostAction("host_next")}
              className="flex w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-blue-500 to-fuchsia-500 px-5 py-4 font-display text-base font-bold text-white shadow-[0_0_30px_rgba(99,102,241,0.35)] transition hover:brightness-110 disabled:opacity-50"
            >
              {question.number < question.total ? "Следующий вопрос" : "Итоги раунда"}
              <ChevronRight className="h-5 w-5" />
            </button>
          </div>
        </div>
      )}

      {phase === "ROUND_RESULTS" && (
        <div className="flex flex-1 flex-col gap-3">
          <div className="text-center">
            <Badge tone="blue">Итоги раунда</Badge>
            <h1 className="mt-2 font-display text-2xl font-extrabold text-white">{state.round?.title || "Раунд завершён"}</h1>
          </div>
          <Leaderboard entries={state.leaderboard} compact limit={12} />
          <div className="mt-auto">
            <button
              type="button"
              disabled={pending}
              onClick={() => isHostAction("host_next")}
              className="flex w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-blue-500 to-fuchsia-500 px-5 py-4 font-display text-base font-bold text-white disabled:opacity-50"
            >
              {state.round && state.round.index + 1 < state.round.total ? "Следующий раунд" : "К финалу"}
              <ChevronRight className="h-5 w-5" />
            </button>
          </div>
        </div>
      )}

      {phase === "PAUSED" && (
        <GlassCard className="flex flex-1 flex-col items-center justify-center p-6 text-center">
          <RemotePairing code={roomCode} token={hostToken} />
          <div className="text-5xl">⏸</div>
          <h1 className="mt-3 font-display text-3xl font-extrabold text-white">Пауза</h1>
          <p className="mt-2 text-sm text-slate-300">
            Игра остановлена. Можно налить воды и вернуться, когда все будут готовы.
          </p>
          <button
            type="button"
            disabled={pending}
            onClick={() => isHostAction("host_resume")}
            className="mt-6 flex w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-emerald-500 to-cyan-500 px-5 py-4 font-display text-base font-bold text-white disabled:opacity-50"
          >
            <RotateCcw className="h-5 w-5" /> Продолжить игру
          </button>
          <button
            type="button"
            onClick={() => {
              if (window.confirm("Завершить игру досрочно?")) isHostAction("host_finish");
            }}
            className="mt-3 flex w-full items-center justify-center gap-2 rounded-2xl border border-rose-400/25 bg-rose-500/10 px-5 py-3 text-sm font-semibold text-rose-200"
          >
            <Square className="h-4 w-4" /> Завершить игру
          </button>
        </GlassCard>
      )}

      {phase === "FINISHED" && (
        <div className="flex flex-1 flex-col gap-3">
          <div className="text-center">
            <Badge tone="gold">
              <Crown className="h-3.5 w-3.5" /> Финал
            </Badge>
            <h1 className="mt-2 font-display text-2xl font-extrabold text-white">Игра завершена!</h1>
          </div>
          <Podium entries={state.leaderboard} compact />
          <AwardsList awards={state.awards} />
          <Leaderboard entries={state.leaderboard} compact limit={8} />
          <div className="mt-auto grid grid-cols-2 gap-2">
            <TvScreenButton
              code={roomCode}
              className="flex items-center justify-center gap-2 rounded-2xl border border-white/10 bg-white/5 px-4 py-3 text-sm font-semibold text-slate-200"
            />
            <button
              type="button"
              onClick={() => navigate(`/admin/builder?room=${roomCode}`)}
              className="rounded-2xl bg-gradient-to-r from-blue-500 to-fuchsia-500 px-4 py-3 text-sm font-bold text-white"
            >
              Новая игра
            </button>
          </div>
        </div>
      )}

      {errorText && (
        <div className="fixed inset-x-3 bottom-3 z-50 mx-auto flex max-w-md items-start gap-2 rounded-2xl border border-rose-400/35 bg-rose-950/95 px-4 py-3 text-sm text-rose-100 shadow-2xl">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span className="flex-1">{errorText}</span>
          <button
            type="button"
            onClick={() => {
              setActionError(null);
              clearError();
            }}
            className="text-rose-200/70"
          >
            ✕
          </button>
        </div>
      )}
    </main>
  );
}

function phaseLabel(phase: string): string {
  const labels: Record<string, string> = {
    LOBBY: "Лобби",
    QUESTION_PREVIEW: "Готовим вопрос",
    ANSWERING: "Идёт вопрос",
    BUZZER_LOCKED: "BUZZ — ответ",
    REVEAL: "Правильный ответ",
    ROUND_RESULTS: "Итоги раунда",
    PAUSED: "Пауза",
    FINISHED: "Финал",
  };
  return labels[phase] || phase;
}
