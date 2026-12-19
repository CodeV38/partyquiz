import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import {
  AlertTriangle,
  CheckCircle2,
  Clock3,
  Coins,
  Crown,
  LogIn,
  Sparkles,
  UserRound,
  Users,
  Volume2,
  VolumeX,
  XCircle,
} from "lucide-react";
import { api, ApiError } from "../api";
import { useGameSocket } from "../hooks/useGameSocket";
import { AnswerButton } from "../components/ui/AnswerButton";
import { Badge } from "../components/ui/Badge";
import { BuzzButton } from "../components/ui/BuzzButton";
import { GlassCard } from "../components/ui/GlassCard";
import { PlayerQuestionsForm } from "../components/PlayerQuestionsForm";
import { Leaderboard } from "../components/ui/Leaderboard";
import { Podium } from "../components/ui/Podium";
import { TimerBar } from "../components/ui/TimerBar";
import { playBuzz, playSelect, playMiss, playReveal, setSoundEnabled, soundEnabled } from "../lib/audio";
import {
  categoryLabel,
  clearStoredPlayer,
  cn,
  formatScore,
  mediaUrl,
  readStoredPlayer,
  saveStoredPlayer,
  type StoredPlayer,
} from "../lib/utils";
import type { RoomInfo } from "../types";
import confetti from "canvas-confetti";

export function PlayerPage() {
  const { roomCode: rawCode } = useParams();
  const roomCode = (rawCode || "").toUpperCase();
  const location = useLocation();
  const navigate = useNavigate();
  const bindFromUrl = useMemo(() => new URLSearchParams(location.search).get("bind"), [location.search]);

  const [stored, setStored] = useState<StoredPlayer | null>(() => readStoredPlayer(roomCode));
  const [roomInfo, setRoomInfo] = useState<RoomInfo | null>(null);
  const [roomError, setRoomError] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [teamName, setTeamName] = useState("");
  const [joining, setJoining] = useState(false);
  const [joinError, setJoinError] = useState<string | null>(null);
  const [bindBanner, setBindBanner] = useState<string | null>(null);
  const [selectedIndex, setSelectedIndex] = useState<number | null>(null);
  const [wagerInput, setWagerInput] = useState(0);
  const [sound, setSound] = useState(soundEnabled());
  const bindHandledRef = useRef(false);

  const token = stored?.player_token;
  const { state, status, lastError, send, clearError } = useGameSocket({
    roomCode: roomCode || undefined,
    role: "player",
    token,
    enabled: Boolean(stored && roomCode),
  });

  useEffect(() => {
    if (!roomCode) return;
    api
      .getRoom(roomCode)
      .then(setRoomInfo)
      .catch((err) => setRoomError(err instanceof ApiError ? err.message : "Комната не найдена"));
  }, [roomCode]);

  const lastResult = useRef<string | null>(null);
  useEffect(() => {
    if (state?.phase !== "REVEAL" || !state.question || !stored || lastResult.current === state.question.instance_id) return;
    lastResult.current = state.question.instance_id;
    const team = state.players.find(p => p.id === stored.player_id)?.team_id;
    const result = state.results?.find(r => r.player_id === stored.player_id || (team && r.team_id === team));
    if (result && sound) result.is_correct ? playReveal() : playMiss();
  }, [state, stored, sound]);

  // Если игрок ещё не входил, а в ссылке есть bind-токен — подставим имя из анкеты.
  useEffect(() => {
    if (!bindFromUrl || stored || !roomCode) return;
    api
      .getBindInfo(roomCode, bindFromUrl)
      .then((info) => {
        if (info.valid && info.display_name) {
          setName((prev) => prev || info.display_name || "");
          setBindBanner(`Анкета найдена: ${info.display_name}. Подтверди имя и войди в игру.`);
        }
      })
      .catch(() => undefined);
  }, [bindFromUrl, stored, roomCode]);

  // Если игрок уже в комнате, а в ссылке bind-токен — привяжем Telegram к текущему профилю.
  useEffect(() => {
    if (!bindFromUrl || !stored || !roomCode || bindHandledRef.current) return;
    bindHandledRef.current = true;
    api
      .bindPlayer(roomCode, { bind_token: bindFromUrl, player_token: stored.player_token })
      .then(() => setBindBanner("Telegram привязан к твоему игровому профилю ✨"))
      .catch((err) => setJoinError(err instanceof ApiError ? err.message : "Не удалось привязать Telegram"))
      .finally(() => navigate(`/play/${roomCode}`, { replace: true }));
  }, [bindFromUrl, stored, roomCode, navigate]);

  const questionInstance = state?.question?.instance_id || null;
  useEffect(() => {
    setSelectedIndex(null);
    // Для «Ва-банка» ползунок стартует с максимальной ставки (весь баланс).
    if (state?.phase === "QUESTION_PREVIEW" && state.question?.is_wager) {
      const me = state.players.find((p) => p.id === stored?.player_id);
      const balance = Math.max(0, me?.score ?? 0);
      const existing = state.wager?.my_amount;
      setWagerInput(existing !== null && existing !== undefined ? Math.min(balance, Math.max(0, existing)) : balance);
    } else {
      setWagerInput(0);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [questionInstance]);

  useEffect(() => {
    if (state?.phase === "FINISHED" && state.leaderboard.length) {
      confetti({ particleCount: 70, spread: 65, origin: { y: 0.65 }, scalar: 0.8 });
    }
  }, [state?.phase, state?.leaderboard.length]);

  const join = async (event: FormEvent) => {
    event.preventDefault();
    if (!roomCode) return;
    setJoining(true);
    setJoinError(null);
    try {
      const result = await api.joinRoom(roomCode, {
        name: name.trim(),
        team_name: roomInfo?.mode === "team" ? teamName.trim() || "Без команды" : null,
        bind_token: bindFromUrl || null,
      });
      const newStored: StoredPlayer = {
        player_token: result.player_token,
        player_id: result.player_id,
        name: result.name,
      };
      saveStoredPlayer(roomCode, newStored);
      setStored(newStored);
      if (bindFromUrl) navigate(`/play/${roomCode}`, { replace: true });
    } catch (err) {
      setJoinError(err instanceof ApiError ? err.message : "Не удалось войти в комнату");
    } finally {
      setJoining(false);
    }
  };

  const toggleSound = () => {
    const next = !sound;
    setSound(next);
    setSoundEnabled(next);
    if (next) playSelect();
  };

  const leaveSession = () => {
    if (!roomCode) return;
    clearStoredPlayer(roomCode);
    setStored(null);
    setSelectedIndex(null);
    setName("");
  };

  const submitAnswer = (index: number) => {
    if (!state?.question?.instance_id || !state.can.answer) return;
    navigator.vibrate?.(30);
    if (sound) playSelect();
    setSelectedIndex(index);
    const ok = send({
      type: "submit_answer",
      question_instance_id: state.question.instance_id,
      selected_option_index: index,
    });
    if (!ok) setSelectedIndex(null);
  };

  const pressBuzz = () => {
    if (!state || !state.can.buzz || !state.question?.instance_id) return;
    navigator.vibrate?.([30, 40, 60]);
    if (sound) playBuzz();
    send({ type: "press_buzzer", question_instance_id: state.question.instance_id });
  };

  const sendWager = (amount: number) => {
    if (!state?.question?.instance_id || !state.can.wager) return;
    const balance = Math.max(0, state.players.find((p) => p.id === stored?.player_id)?.score ?? 0);
    const value = Math.max(0, Math.min(balance, Math.round(Number.isFinite(amount) ? amount : 0)));
    navigator.vibrate?.(20);
    if (sound) playSelect();
    send({ type: "submit_wager", question_instance_id: state.question.instance_id, amount: value });
  };

  if (!roomCode) {
    return <SimpleMessage title="Не указан код комнаты" text="Откройте ссылку или QR-код с экрана ведущего." />;
  }

  if (!stored) {
    return (
      <main className="mx-auto flex min-h-[100dvh] w-full max-w-md flex-col justify-center px-4 py-8">
        <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }}>
          <GlassCard glow className="p-6">
            <div className="mb-1 flex items-center gap-2 text-sm font-semibold text-cyan-200">
              <Sparkles className="h-4 w-4" />
              Вход в игру
            </div>
            <h1 className="font-display text-2xl font-extrabold text-white">{roomInfo?.title || `Комната ${roomCode}`}</h1>
            <div className="mt-1 text-sm text-slate-400">
              Код комнаты: <span className="font-display font-bold tracking-widest text-white">{roomCode}</span>
            </div>

            {bindBanner && (
              <div className="mt-4 rounded-xl border border-yellow-300/30 bg-yellow-300/10 p-3 text-sm text-yellow-100">
                {bindBanner}
              </div>
            )}

            {roomError ? (
              <div className="mt-5 rounded-xl border border-rose-400/30 bg-rose-500/10 p-4 text-sm text-rose-100">
                {roomError}
              </div>
            ) : roomInfo && roomInfo.status !== "lobby" ? (
              <div className="mt-5 rounded-xl border border-amber-400/30 bg-amber-500/10 p-4 text-sm text-amber-100">
                Игра уже началась — войти в лобби больше нельзя.
              </div>
            ) : (
              <form onSubmit={join} className="mt-5 space-y-4">
                <label className="block">
                  <span className="mb-1.5 block text-xs font-medium text-slate-400">Твоё имя</span>
                  <div className="relative">
                    <UserRound className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-500" />
                    <input
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      maxLength={40}
                      placeholder="Как тебя звать?"
                      className="w-full rounded-xl border border-white/10 bg-slate-950/50 py-3 pl-11 pr-4 text-white outline-none focus:border-blue-400/60 focus:ring-2 focus:ring-blue-400/20"
                      autoFocus
                    />
                  </div>
                </label>
                {roomInfo?.mode === "team" && (
                  <label className="block">
                    <span className="mb-1.5 block text-xs font-medium text-slate-400">Команда</span>
                    <div className="relative">
                      <Users className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-500" />
                      <input
                        value={teamName}
                        onChange={(e) => setTeamName(e.target.value)}
                        maxLength={40}
                        placeholder="Название команды (можно новое)"
                        className="w-full rounded-xl border border-white/10 bg-slate-950/50 py-3 pl-11 pr-4 text-white outline-none focus:border-blue-400/60 focus:ring-2 focus:ring-blue-400/20"
                      />
                    </div>
                  </label>
                )}
                {joinError && <div className="rounded-xl border border-rose-400/30 bg-rose-500/10 p-3 text-sm text-rose-100">{joinError}</div>}
                <button
                  type="submit"
                  disabled={joining || !name.trim() || !roomInfo}
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-5 py-3.5 font-display text-sm font-bold text-white shadow-[0_0_30px_rgba(59,130,246,0.35)] transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <LogIn className="h-4 w-4" />
                  {joining ? "Входим..." : "Войти в игру"}
                </button>
              </form>
            )}
          </GlassCard>
          <button
            type="button"
            onClick={() => navigate("/")}
            className="mt-4 w-full rounded-xl border border-white/10 bg-white/5 py-3 text-sm font-semibold text-slate-300 transition hover:bg-white/10"
          >
            На главную
          </button>
        </motion.div>
      </main>
    );
  }

  if (status === "error") {
    return (
      <SimpleMessage
        title="Сессия недействительна"
        text={lastError || "Не удалось восстановить вход. Возможно, игра пересоздана."}
        actionLabel="Войти заново"
        onAction={leaveSession}
      />
    );
  }

  const phase = state?.phase || "LOADING";
  const question = state?.question || null;
  const myId = stored.player_id;
  const myPlayer = state?.players.find((p) => p.id === myId);
  const myTeamId = myPlayer?.team_id ?? null;
  const totalMs = (question?.time_limit_sec || 0) * 1000;
  const myResult = state?.results?.find(
    (r) => r.player_id === myId || (state.mode === "team" && myTeamId !== null && r.team_id === myTeamId),
  );
  const iAmFailed = Boolean(state?.buzzer.failed_player_ids.includes(myId));
  const winnerIsMe = Boolean(state && state.buzzer.winner_id === myId);
  const iAmObserver = Boolean(state?.can.is_observer);
  const canSaveSound = true;
  const myBalance = Math.max(0, myPlayer?.score ?? 0);
  const wagerValue = Math.max(0, Math.min(myBalance, Math.round(wagerInput || 0)));
  const myWager = state?.wager.my_amount ?? null;
  const wagerChanged = myWager === null || myWager !== wagerValue;

  return (
    <main className="relative mx-auto flex min-h-[100dvh] w-full max-w-md flex-col overflow-x-hidden px-3 pb-[max(1rem,env(safe-area-inset-bottom))] pt-3">
      <header className="flex items-center justify-between gap-2 pb-3">
        <div className="min-w-0">
          <div className="truncate font-display text-sm font-bold text-white">{state?.title || roomInfo?.title || "PartyQuiz"}</div>
          <div className="flex items-center gap-2 text-[11px] text-slate-400">
            <span>{stored.name}</span>
            {myPlayer?.team_name && <span>· {myPlayer.team_name}</span>}
            <span
              className={cn(
                "inline-block h-1.5 w-1.5 rounded-full",
                status === "open" ? "bg-emerald-400" : "animate-pulse bg-amber-400",
              )}
              title={status === "open" ? "Соединение есть" : "Переподключение..."}
            />
          </div>
        </div>
        <div className="flex items-center gap-2">
          {canSaveSound && (
            <button
              type="button"
              onClick={toggleSound}
              className="rounded-xl border border-white/10 bg-white/5 p-2 text-slate-300"
              aria-label={sound ? "Выключить звук" : "Включить звук"}
            >
              {sound ? <Volume2 className="h-4 w-4" /> : <VolumeX className="h-4 w-4" />}
            </button>
          )}
          <div className="rounded-xl border border-white/10 bg-white/5 px-2.5 py-1.5 font-display text-xs font-bold tracking-wider text-slate-200">
            {roomCode}
          </div>
        </div>
      </header>

      <AnimatePresence>
        {bindBanner && (
          <motion.div
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            className="mb-3 flex items-start gap-2 rounded-xl border border-emerald-400/30 bg-emerald-500/10 p-3 text-sm text-emerald-100"
          >
            <Sparkles className="mt-0.5 h-4 w-4 shrink-0" />
            <span className="flex-1">{bindBanner}</span>
            <button type="button" onClick={() => setBindBanner(null)} className="text-emerald-200/70">✕</button>
          </motion.div>
        )}
      </AnimatePresence>

      {!state ? (
        <div className="flex flex-1 flex-col items-center justify-center gap-3 text-center text-slate-300">
          <div className="h-10 w-10 animate-spin rounded-full border-2 border-white/15 border-t-cyan-300" />
          <div className="font-display text-sm font-semibold">Подключаемся к комнате...</div>
          <div className="text-xs text-slate-500">Если долго — проверьте Wi-Fi и обновите страницу</div>
        </div>
      ) : (
        <div className="flex flex-1 flex-col gap-3">
          {(phase === "ANSWERING" || phase === "BUZZER_LOCKED" || phase === "PAUSED") && question && (
            <TimerBar
              timerKey={`${question.instance_id}-${phase}`}
              remainingMs={state.timer.frozen && phase === "PAUSED" ? state.timer.remaining_ms : state.timer.remaining_ms}
              totalMs={totalMs}
              frozen={state.timer.frozen}
              compact
            />
          )}

          {phase === "LOBBY" && (
            <>
            {!state.rehearsal && <PlayerQuestionsForm key={roomCode} code={roomCode} token={stored.player_token} />}
            <GlassCard className="flex flex-1 flex-col justify-between p-5">
              <div>
                <Badge tone="green">Ты в игре</Badge>
                <h1 className="mt-4 font-display text-3xl font-extrabold text-white">Привет, {stored.name}!</h1>
                {myPlayer?.team_name && <div className="mt-1 text-sm text-cyan-200">Команда: {myPlayer.team_name}</div>}
                <p className="mt-3 text-sm leading-relaxed text-slate-300">
                  Расположи телефон рядом — скоро ведущий запустит первый вопрос. Смотри на большой экран и не зевай!
                </p>
              </div>
              <div className="mt-5 rounded-2xl border border-white/10 bg-white/5 p-4">
                <div className="mb-2 flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-slate-400">
                  <span>Участники</span>
                  <span>{state.players.length}</span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {state.players.map((p) => (
                    <span
                      key={p.id}
                      className={cn(
                        "rounded-full border px-2.5 py-1 text-xs font-medium",
                        p.id === myId ? "border-cyan-300/40 bg-cyan-400/15 text-cyan-100" : "border-white/10 bg-white/5 text-slate-300",
                      )}
                    >
                      {p.name}
                    </span>
                  ))}
                </div>
              </div>
            </GlassCard>
            </>
          )}

          {phase === "QUESTION_PREVIEW" && question && question.is_wager && (
            <GlassCard className="flex flex-1 flex-col p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Badge tone="gold">
                  <Coins className="h-3.5 w-3.5" /> Ва-банк
                </Badge>
                <span className="text-[11px] font-semibold uppercase tracking-widest text-slate-400">
                  Вопрос {question.number} из {question.total}
                </span>
              </div>

              <div className="mt-4 text-center">
                <div className="text-[11px] font-semibold uppercase tracking-widest text-slate-400">Тема вопроса</div>
                <div className="mt-2 inline-flex max-w-full rounded-2xl border border-amber-300/25 bg-amber-400/10 px-4 py-2 font-display text-lg font-bold leading-snug text-amber-50 [overflow-wrap:anywhere]">
                  {question.round_title || categoryLabel(question.round_category || "") || "На удачу"}
                </div>
              </div>

              {question.is_personal && (
                <div className="gold-violet mt-4 w-full rounded-2xl border p-3 text-center">
                  <div className="flex items-center justify-center gap-2 font-display text-sm font-bold text-yellow-100">
                    <Sparkles className="h-4 w-4" /> Личный раунд
                  </div>
                  <div className="mt-1 text-xs text-yellow-100/75">Герой вопроса: {question.target_display_name}</div>
                </div>
              )}

              {iAmObserver ? (
                <div className="mt-5 rounded-2xl border border-yellow-300/30 bg-yellow-300/10 p-4 text-center text-sm leading-relaxed text-yellow-100">
                  Это вопрос про тебя — сегодня ты наблюдатель и ставку не делаешь. Болей за остальных!
                </div>
              ) : !state.can.wager ? (
                <div className="mt-5 rounded-2xl border border-white/10 bg-white/5 p-4 text-center text-sm leading-relaxed text-slate-300">
                  Ставки на этот вопрос уже не принимаются. Дождись показа вопроса.
                </div>
              ) : (
                <>
                  <p className="mt-4 text-center text-sm leading-relaxed text-slate-300">
                    Ты пока не видишь вопрос. Поставь часть очков: <b className="text-emerald-200">верный ответ прибавит</b>{" "}
                    ставку к счёту, <b className="text-rose-200">неверный — вычтет</b> её.
                  </p>

                  <div className="mt-4 rounded-2xl border border-white/10 bg-white/5 p-4">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold uppercase tracking-wide text-slate-400">Твой баланс</span>
                      <span className="font-display text-lg font-extrabold text-white">{formatScore(myBalance)}</span>
                    </div>

                    <div className="mt-3 text-center">
                      <div className="text-[11px] font-semibold uppercase tracking-widest text-slate-400">Ставка</div>
                      <div className="mt-1 font-display text-4xl font-extrabold text-amber-200">{formatScore(wagerValue)}</div>
                    </div>

                    <input
                      type="range"
                      min={0}
                      max={Math.max(1, myBalance)}
                      step={1}
                      value={wagerValue}
                      disabled={myBalance === 0}
                      onChange={(e) => setWagerInput(Number(e.target.value))}
                      className="mt-3 h-3 w-full cursor-pointer accent-amber-400 disabled:cursor-not-allowed disabled:opacity-40"
                      aria-label="Сумма ставки"
                    />

                    <div className="mt-3 flex items-center gap-2">
                      <label className="text-xs font-semibold text-slate-400" htmlFor="wager-amount">
                        Ввести
                      </label>
                      <input
                        id="wager-amount"
                        type="number"
                        inputMode="numeric"
                        min={0}
                        max={myBalance}
                        step={1}
                        value={wagerValue}
                        disabled={myBalance === 0}
                        onChange={(e) => {
                          const next = Number(e.target.value);
                          setWagerInput(Number.isFinite(next) ? Math.max(0, Math.min(myBalance, Math.round(next))) : 0);
                        }}
                        className="min-h-[48px] w-28 rounded-xl border border-white/10 bg-slate-950/50 px-3 text-center font-display text-base font-bold text-white outline-none focus:border-amber-400/60 disabled:opacity-50"
                      />
                      <span className="text-xs text-slate-400">из {formatScore(myBalance)}</span>
                    </div>

                    <div className="mt-3 grid grid-cols-3 gap-2">
                      <button
                        type="button"
                        disabled={myBalance === 0}
                        onClick={() => setWagerInput(0)}
                        className="min-h-[48px] rounded-xl border border-white/10 bg-white/5 px-2 text-xs font-bold text-slate-200 transition active:scale-[0.98] disabled:opacity-40"
                      >
                        Ноль
                      </button>
                      <button
                        type="button"
                        disabled={myBalance === 0}
                        onClick={() => setWagerInput(Math.floor(myBalance / 2))}
                        className="min-h-[48px] rounded-xl border border-white/10 bg-white/5 px-2 text-xs font-bold text-slate-200 transition active:scale-[0.98] disabled:opacity-40"
                      >
                        Половина
                      </button>
                      <button
                        type="button"
                        disabled={myBalance === 0}
                        onClick={() => setWagerInput(myBalance)}
                        className="min-h-[48px] rounded-xl border border-amber-300/30 bg-amber-400/15 px-2 text-xs font-bold text-amber-100 transition active:scale-[0.98] disabled:opacity-40"
                      >
                        Всё
                      </button>
                    </div>

                    {myBalance === 0 && (
                      <div className="mt-3 rounded-xl border border-white/10 bg-slate-950/40 px-3 py-2 text-xs leading-relaxed text-slate-400">
                        На счету 0 очков — доступна только ставка 0. Риска нет, но и прибавки тоже.
                      </div>
                    )}
                  </div>

                  {myWager !== null && (
                    <div
                      className={cn(
                        "mt-3 flex items-center justify-center gap-2 rounded-xl border px-3 py-2.5 text-sm font-semibold",
                        wagerChanged
                          ? "border-amber-300/25 bg-amber-400/10 text-amber-100"
                          : "border-emerald-300/30 bg-emerald-500/10 text-emerald-200",
                      )}
                    >
                      {!wagerChanged && <CheckCircle2 className="h-4 w-4 shrink-0" />}
                      {wagerChanged
                        ? `Подтверждено: ${formatScore(myWager)}. Нажми, чтобы обновить ставку.`
                        : `Ставка ${formatScore(myWager)} принята. Можно изменить до показа вопроса.`}
                    </div>
                  )}

                  <button
                    type="button"
                    disabled={!wagerChanged}
                    onClick={() => sendWager(wagerValue)}
                    className="mt-3 flex min-h-[56px] w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-amber-400 to-orange-500 px-5 py-4 font-display text-base font-bold text-slate-950 shadow-[0_0_28px_rgba(245,158,11,0.3)] transition hover:brightness-105 active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    <Coins className="h-5 w-5" />
                    {myWager === null ? "Подтвердить ставку" : wagerChanged ? "Обновить ставку" : "Ставка подтверждена"}
                  </button>
                  <p className="mt-3 text-center text-xs text-slate-500">
                    После показа вопроса ставку изменить будет нельзя.
                  </p>
                </>
              )}
            </GlassCard>
          )}

          {phase === "QUESTION_PREVIEW" && question && !question.is_wager && (
            <GlassCard className="flex flex-1 flex-col items-center justify-center p-6 text-center">
              <Badge tone="blue">{question.round_title || categoryLabel(question.round_category || "")}</Badge>
              <div className="mt-4 text-xs font-semibold uppercase tracking-widest text-slate-400">
                Вопрос {question.number} из {question.total}
              </div>
              {question.is_personal && (
                <div className="gold-violet mt-4 w-full rounded-2xl border p-4">
                  <div className="flex items-center justify-center gap-2 font-display text-sm font-bold text-yellow-100">
                    <Sparkles className="h-4 w-4" /> Личный раунд
                  </div>
                  <div className="mt-1 text-xs text-yellow-100/75">Герой вопроса: {question.target_display_name}</div>
                </div>
              )}
              <h1 className="mt-4 font-display text-2xl font-bold leading-snug text-white [overflow-wrap:anywhere]">{question.text || "—"}</h1>
              <p className="mt-5 text-sm text-slate-400">Приготовься — ведущий вот-вот запустит таймер.</p>
            </GlassCard>
          )}

          {(phase === "ANSWERING" || phase === "BUZZER_LOCKED" || phase === "REVEAL" || phase === "PAUSED") && question && (
            <div className="flex flex-1 flex-col gap-3">
              {phase === "PAUSED" && (
                <div className="rounded-2xl border border-amber-400/30 bg-amber-500/10 p-4 text-center text-sm font-semibold text-amber-100">
                  ⏸ Ведущий поставил игру на паузу
                </div>
              )}
              {question.is_personal && (
                <div className="gold-violet rounded-2xl border px-4 py-3">
                  <div className="flex items-center gap-2 font-display text-xs font-bold uppercase tracking-wide text-yellow-100">
                    <Sparkles className="h-4 w-4" /> Личный раунд
                  </div>
                  <div className="mt-1 text-sm text-yellow-50/90">Герой вопроса: <b>{question.target_display_name}</b></div>
                  {iAmObserver && (
                    <div className="mt-2 rounded-xl bg-black/20 px-3 py-2 text-xs text-yellow-100/80">
                      Это вопрос про тебя — сегодня ты наблюдатель и не можешь отвечать. Болей за остальных!
                    </div>
                  )}
                </div>
              )}

              <div className="text-center">
                <div className="text-[11px] font-semibold uppercase tracking-widest text-slate-400">
                  {question.number} / {question.total} ·{" "}
                  {question.is_wager ? "Ва-банк" : `${question.points} баллов`}
                </div>
                {question.is_wager && phase !== "REVEAL" && (
                  <div className="mx-auto mt-2 inline-flex items-center gap-1.5 rounded-full border border-amber-300/30 bg-amber-400/15 px-3 py-1 text-xs font-bold text-amber-100">
                    <Coins className="h-3.5 w-3.5" />
                    {myWager !== null && myWager !== undefined
                      ? `Твоя ставка: ${formatScore(myWager)}`
                      : "Ты не сделал ставку — вопрос не принесёт очков"}
                  </div>
                )}
                <h1 className="mt-2 font-display text-xl font-bold leading-snug text-white [overflow-wrap:anywhere]">
                  {question.text || "—"}
                </h1>
              </div>

              {question.media_type === "image" && question.media_url && (
                <div className="flex justify-center overflow-hidden rounded-2xl border border-white/10 bg-black/25 p-2">
                  <img src={mediaUrl(question.media_url)} alt="Медиа вопроса" className="max-h-52 w-auto object-contain" />
                </div>
              )}
              {question.media_type === "audio" && phase !== "REVEAL" && (
                <div className="rounded-2xl border border-fuchsia-300/25 bg-fuchsia-500/10 px-4 py-3 text-center text-sm text-fuchsia-100">
                  🎵 Музыка играет на большом экране — слушай внимательно!
                </div>
              )}

              {question.question_type === "buzzer" ? (
                <div className="flex flex-1 flex-col items-center justify-center gap-4 py-2">
                  {phase === "BUZZER_LOCKED" ? (
                    <div
                      className={cn(
                        "w-full rounded-3xl border p-6 text-center",
                        winnerIsMe ? "border-yellow-300/50 bg-yellow-300/15" : "border-white/15 bg-white/5",
                      )}
                    >
                      <div className="text-4xl">{winnerIsMe ? "⚡" : "🎤"}</div>
                      <div className="mt-3 font-display text-2xl font-extrabold text-white">
                        {winnerIsMe ? "Ты нажал первым!" : `Отвечает ${state.buzzer.winner_name}`}
                      </div>
                      <div className="mt-2 text-sm text-slate-300">
                        {winnerIsMe ? "Отвечай вслух — ведущий засчитает ответ." : "Подожди вердикт ведущего."}
                      </div>
                    </div>
                  ) : iAmObserver ? (
                    <div className="w-full rounded-2xl border border-yellow-300/30 bg-yellow-300/10 p-5 text-center text-sm text-yellow-100">
                      {question.round_category === "player_questions" ? "Это твой вопрос — дождись ответа других игроков." : "Ты герой этого вопроса — кнопка BUZZ недоступна."}
                    </div>
                  ) : iAmFailed ? (
                    <div className="w-full rounded-2xl border border-rose-400/30 bg-rose-500/10 p-5 text-center text-sm text-rose-100">
                      Ты уже ошибся в этом вопросе. Дождись, пока ответят другие.
                    </div>
                  ) : (
                    <>
                      <BuzzButton disabled={!state.can.buzz || phase === "PAUSED"} onPress={pressBuzz} />
                      <div className="text-center text-sm text-slate-400">
                        {state.can.buzz ? "Жми, как только готов отвечать!" : phase === "PAUSED" ? "Игра на паузе" : "BUZZ пока недоступен"}
                      </div>
                    </>
                  )}
                  {phase === "ANSWERING" && state.buzzer.failed_player_ids.length > 0 && (
                    <div className="text-xs text-slate-400">Уже ошиблись: {state.buzzer.failed_player_ids.length}. Есть ещё шанс!</div>
                  )}
                </div>
              ) : (
                <div className="grid grid-cols-1 gap-2.5">
                  {(question.options || []).map((option, index) => {
                    const selected = selectedIndex === index;
                    const isCorrect = phase === "REVEAL" && question.correct_option_index === index;
                    const isWrong = phase === "REVEAL" && myResult?.selected_option_index === index && question.correct_option_index !== index;
                    const disabled = phase !== "ANSWERING" || !state.can.answer || selectedIndex !== null;
                    return (
                      <AnswerButton
                        key={index}
                        index={index}
                        text={option}
                        compact
                        selected={selected || (phase === "REVEAL" && myResult?.selected_option_index === index)}
                        correct={isCorrect}
                        wrong={isWrong}
                        revealed={phase === "REVEAL"}
                        disabled={disabled}
                        onClick={disabled ? undefined : () => submitAnswer(index)}
                      />
                    );
                  })}
                </div>
              )}

              {phase === "ANSWERING" && question.question_type !== "buzzer" && state.can.already_answered && !iAmObserver && (
                <div className="flex items-center justify-center gap-2 rounded-2xl border border-cyan-300/25 bg-cyan-400/10 px-4 py-3 text-sm font-semibold text-cyan-100">
                  <CheckCircle2 className="h-4 w-4" /> Ответ принят. Ждём остальных!
                </div>
              )}

              {phase === "REVEAL" && (
                <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="space-y-2.5">
                  <div className="flex items-center justify-between gap-3 rounded-2xl border border-white/10 bg-white/5 px-4 py-3">
                    <div className="text-sm text-slate-300">Правильный ответ</div>
                    <div className="text-right font-display text-sm font-bold text-emerald-200">
                      {question.question_type === "buzzer"
                        ? question.correct_answer_text || "—"
                        : question.options?.[question.correct_option_index ?? -1] || "—"}
                    </div>
                  </div>
                  <div
                    className={cn(
                      "rounded-2xl border p-4 text-center",
                      myResult?.is_correct
                        ? "border-emerald-300/35 bg-emerald-500/12"
                        : myResult
                          ? "border-rose-400/30 bg-rose-500/10"
                          : "border-white/10 bg-white/5",
                    )}
                  >
                    {myResult ? (
                      <>
                        <div className="flex items-center justify-center gap-2 font-display text-lg font-bold text-white">
                          {myResult.is_correct ? <CheckCircle2 className="h-5 w-5 text-emerald-300" /> : <XCircle className="h-5 w-5 text-rose-300" />}
                          {myResult.is_correct ? "Верно!" : "Неверно"}
                        </div>
                        {question.is_wager ? (
                          <div className="mt-1 text-sm text-slate-300">
                            {myResult.wager_amount !== null && myResult.wager_amount !== undefined && (
                              <div className="text-xs text-amber-200/85">Ставка: {formatScore(myResult.wager_amount)}</div>
                            )}
                            <div
                              className={cn(
                                "mt-0.5 font-display text-base font-bold",
                                myResult.points_awarded > 0
                                  ? "text-emerald-300"
                                  : myResult.points_awarded < 0
                                    ? "text-rose-300"
                                    : "text-slate-300",
                              )}
                            >
                              {myResult.points_awarded > 0
                                ? `+${formatScore(myResult.points_awarded)} к счёту`
                                : myResult.points_awarded < 0
                                  ? `−${formatScore(Math.abs(myResult.points_awarded))} со счёта`
                                  : "Ставка 0 — счёт не изменился"}
                            </div>
                          </div>
                        ) : (
                          <div className="mt-1 text-sm text-slate-300">
                            {myResult.is_correct ? `+${formatScore(myResult.points_awarded)} баллов` : "В следующий раз получится"}
                          </div>
                        )}
                      </>
                    ) : (
                      <div className="flex items-center justify-center gap-2 text-sm text-slate-300">
                        <Clock3 className="h-4 w-4" />
                        {question.is_wager
                          ? "Ты не ответил на вопрос — ставка не сыграла"
                          : "Ты не успел ответить на этот вопрос"}
                      </div>
                    )}
                  </div>
                </motion.div>
              )}
            </div>
          )}

          {(phase === "ROUND_RESULTS" || phase === "FINISHED") && (
            <div className="flex flex-1 flex-col gap-3">
              {phase === "FINISHED" ? (
                <>
                  <div className="text-center">
                    <Badge tone="gold">
                      <Crown className="h-3.5 w-3.5" /> Игра завершена
                    </Badge>
                    <h1 className="mt-2 font-display text-2xl font-extrabold text-white">Подиум вечера</h1>
                  </div>
                  <Podium entries={state.leaderboard} />
                  <Leaderboard entries={state.leaderboard} compact />
                </>
              ) : (
                <>
                  <div className="text-center">
                    <Badge tone="blue">Итоги раунда</Badge>
                    <h1 className="mt-2 font-display text-2xl font-extrabold text-white">{state.round?.title || "Раунд завершён"}</h1>
                  </div>
                  <Leaderboard entries={state.leaderboard} />
                  <div className="rounded-2xl border border-white/10 bg-white/5 p-3 text-center text-sm text-slate-300">
                    {state.mode === "team" ? "Следующий раунд — готовься с командой!" : "Ведущий скоро запустит следующий раунд."}
                  </div>
                </>
              )}
            </div>
          )}
        </div>
      )}

      <AnimatePresence>
        {lastError && (
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 12 }}
            className="fixed inset-x-3 bottom-[max(0.75rem,env(safe-area-inset-bottom))] z-50 mx-auto flex max-w-md items-start gap-2 rounded-2xl border border-rose-400/35 bg-rose-950/95 px-4 py-3 text-sm text-rose-100 shadow-2xl"
          >
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <span className="flex-1">{lastError}</span>
            <button type="button" onClick={clearError} className="text-rose-200/70">✕</button>
          </motion.div>
        )}
      </AnimatePresence>
    </main>
  );
}

function SimpleMessage({
  title,
  text,
  actionLabel,
  onAction,
}: {
  title: string;
  text: string;
  actionLabel?: string;
  onAction?: () => void;
}) {
  return (
    <main className="mx-auto flex min-h-[100dvh] w-full max-w-md flex-col items-center justify-center px-4 text-center">
      <GlassCard className="w-full p-7">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-rose-500/15 text-rose-200">
          <AlertTriangle className="h-6 w-6" />
        </div>
        <h1 className="mt-4 font-display text-2xl font-bold text-white">{title}</h1>
        <p className="mt-2 text-sm leading-relaxed text-slate-300">{text}</p>
        {actionLabel && onAction && (
          <button
            type="button"
            onClick={onAction}
            className="mt-5 w-full rounded-xl bg-gradient-to-r from-blue-500 to-fuchsia-500 px-4 py-3 font-display text-sm font-bold text-white"
          >
            {actionLabel}
          </button>
        )}
      </GlassCard>
    </main>
  );
}
