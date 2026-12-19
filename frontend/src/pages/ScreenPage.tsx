import { useEffect, useMemo, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { motion } from "framer-motion";
import confetti from "canvas-confetti";
import { Coins, Crown, Gamepad2, Pause, Sparkles, Trophy, Users, Wifi, WifiOff } from "lucide-react";
import { api } from "../api";
import { useGameSocket } from "../hooks/useGameSocket";
import { ANSWER_META, AnswerButton } from "../components/ui/AnswerButton";
import { Badge } from "../components/ui/Badge";
import { GlassCard } from "../components/ui/GlassCard";
import { Leaderboard } from "../components/ui/Leaderboard";
import { MediaPlayer } from "../components/ui/MediaPlayer";
import { Podium } from "../components/ui/Podium";
import { QrCard } from "../components/ui/QrCard";
import { TimerBar } from "../components/ui/TimerBar";
import { playBuzz, playReveal, playFinal, playTick, playJoin } from "../lib/audio";
import { Volume2, VolumeX } from "lucide-react";
import { categoryLabel, cn, formatScore } from "../lib/utils";
import type { AppConfig, GameState } from "../types";

const QUESTION_PHASES = new Set(["QUESTION_PREVIEW", "ANSWERING", "BUZZER_LOCKED", "REVEAL", "PAUSED"]);

export function ScreenPage() {
  const { roomCode: rawCode } = useParams();
  const roomCode = (rawCode || "").toUpperCase();
  const [config, setConfig] = useState<AppConfig | null>(null);
  const { state, status, lastError } = useGameSocket({
    roomCode: roomCode || undefined,
    role: "screen",
    enabled: Boolean(roomCode),
  });
  const prevPhaseRef = useRef<string | null>(null);
  const [sound, setSound] = useState(false);

  useEffect(() => {
    api.getConfig().then(setConfig).catch(() => undefined);
  }, []);

  useEffect(() => {
    if (!state) return;
    const prev = prevPhaseRef.current;
    if (sound && prev && prev !== state.phase && prev !== "PAUSED") {
      if (state.phase === "BUZZER_LOCKED") playBuzz();
      if (state.phase === "ANSWERING" && prev === "QUESTION_PREVIEW") playJoin();
      if (state.phase === "REVEAL") playReveal();
      if (state.phase === "FINISHED") playFinal();
    }
    prevPhaseRef.current = state.phase;
  }, [state, sound]);

  useEffect(() => {
    if (state?.phase === "FINISHED") {
      const timer = window.setTimeout(() => {
        confetti({ particleCount: 160, spread: 75, origin: { y: 0.62 } });
      }, 250);
      return () => window.clearTimeout(timer);
    }
  }, [state?.phase]);

  const playUrl = useMemo(() => `${window.location.origin}/play/${roomCode}`, [roomCode]);
  const surveyUrl = useMemo(() => `${window.location.origin}/survey/${roomCode}`, [roomCode]);
  const botUsername = config?.bot_username || "";
  const botUrl = botUsername ? `https://t.me/${botUsername}?start=room_${roomCode}` : "";

  if (!state) {
    return (
      <ScreenShell>
        <div className="flex flex-1 flex-col items-center justify-center text-center">
          <div className="flex h-16 w-16 items-center justify-center rounded-3xl bg-blue-500/15">
            <Gamepad2 className="h-9 w-9 animate-pulse text-blue-300" />
          </div>
          <h1 className="mt-6 font-display text-4xl font-extrabold text-white">
            {status === "error" || lastError ? "Комната не найдена" : "Подключаемся к игре..."}
          </h1>
          <p className="mt-3 text-lg text-slate-400">
            {status === "error" || lastError ? lastError || "Проверьте код комнаты" : `Код комнаты: ${roomCode}`}
          </p>
        </div>
      </ScreenShell>
    );
  }

  return (
    <ScreenShell>
      <ScreenHeader state={state} status={status} sound={sound} toggle={() => {
        setSound(!sound);
        if (!sound) playJoin();
      }} />
      {/* Быстрые команды ведущего не должны ждать завершения предыдущей анимации. */}
      <motion.div
        key={`${state.phase}-${state.round?.index ?? 0}`}
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.28 }}
        className="relative flex min-h-0 flex-1 flex-col"
      >
        {state.phase === "LOBBY" && (
          <LobbyView state={state} roomCode={roomCode} playUrl={playUrl} surveyUrl={surveyUrl} botUrl={botUrl} />
        )}
        {QUESTION_PHASES.has(state.phase) && state.question && (
          <QuestionView state={state} sound={sound} />
        )}
        {state.phase === "ROUND_RESULTS" && <RoundResultsView state={state} />}
        {state.phase === "FINISHED" && <FinishedView state={state} />}
      </motion.div>
    </ScreenShell>
  );
}

function ScreenShell({ children }: { children: React.ReactNode }) {
  return (
    <main className="relative flex h-screen w-screen flex-col overflow-hidden px-6 py-5 lg:px-10">
      <div className="pointer-events-none absolute -left-40 top-0 h-[420px] w-[420px] rounded-full bg-blue-600/15 blur-3xl" />
      <div className="pointer-events-none absolute -right-32 bottom-0 h-[460px] w-[460px] rounded-full bg-fuchsia-600/12 blur-3xl" />
      <div className="relative z-10 flex min-h-0 flex-1 flex-col">{children}</div>
    </main>
  );
}

function ScreenHeader({ state, status, sound, toggle }: { state: GameState; status: string; sound: boolean; toggle: () => void }) {
  return (
    <header className="mb-4 flex shrink-0 items-center justify-between gap-4">
      <div className="flex min-w-0 items-center gap-3">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-500 to-fuchsia-500 shadow-[0_0_28px_rgba(59,130,246,0.45)]">
          <Gamepad2 className="h-5 w-5 text-white" />
        </div>
        <div className="min-w-0">
          <div className="truncate font-display text-lg font-extrabold text-white neon-text">{state.title}</div>
          <div className="flex items-center gap-2 text-xs text-slate-400">
            {state.round ? (
              <span>
                {state.round.title} · раунд {state.round.index + 1} из {state.round.total}
              </span>
            ) : (
              <span>Лобби</span>
            )}
            <span>·</span>
            <span>{state.mode === "team" ? "командный режим" : "каждый за себя"}</span>
          </div>
        </div>
      </div>
      <div className="flex items-center gap-3">
        <button type="button" onClick={toggle} aria-pressed={sound}
          className="flex shrink-0 items-center gap-2 rounded-full border border-cyan-300/25 bg-cyan-400/10 px-4 py-2 text-sm font-semibold text-cyan-100">
          {sound ? <Volume2 size={18} /> : <VolumeX size={18} />}
          {sound ? "Выключить звук" : "Включить звук"}
        </button>
        {state.mode === "team" && state.teams.length > 0 && (
          <div className="hidden items-center gap-2 xl:flex">
            {state.teams.slice(0, 6).map((team) => (
              <span key={team.id} className="flex items-center gap-1.5 rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-xs font-semibold text-slate-200">
                <span className="h-2 w-2 rounded-full" style={{ backgroundColor: team.color }} />
                {team.name} · {formatScore(team.score)}
              </span>
            ))}
          </div>
        )}
        <div
          className={cn(
            "flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-semibold",
            status === "open"
              ? "border-emerald-400/25 bg-emerald-400/10 text-emerald-200"
              : "border-amber-400/25 bg-amber-400/10 text-amber-200",
          )}
        >
          {status === "open" ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
          {status === "open" ? "Онлайн" : "Переподключение"}
        </div>
        <div className="rounded-xl border border-white/15 bg-white/5 px-4 py-1.5 font-display text-lg font-extrabold tracking-[0.25em] text-white">
          {state.code}
        </div>
      </div>
    </header>
  );
}

function LobbyView({
  state,
  roomCode,
  playUrl,
  surveyUrl,
  botUrl,
}: {
  state: GameState;
  roomCode: string;
  playUrl: string;
  surveyUrl: string;
  botUrl: string;
}) {
  const totalQuestions = state.rounds.reduce((sum, round) => sum + round.questions_count, 0);
  return (
    <div className="grid min-h-0 flex-1 grid-cols-[1.05fr_0.95fr] items-center gap-8">
      <motion.div initial={{ opacity: 0, x: -18 }} animate={{ opacity: 1, x: 0 }} className="flex min-h-0 flex-col justify-center">
        <Badge tone="blue" className="w-fit">
          <Sparkles className="h-3.5 w-3.5" /> Лобби открыто
        </Badge>
        <h1 className="mt-5 font-display text-[clamp(2.5rem,5.2vw,5rem)] font-extrabold leading-[1.03] tracking-tight text-white">
          {state.title}
        </h1>
        <p className="mt-4 max-w-2xl text-xl leading-relaxed text-slate-300">
          Сканируй QR-код, вводи имя и присоединяйся к игре. Чем больше друзей — тем веселее!
        </p>

        <div className="mt-7 flex flex-wrap items-center gap-4">
          <div className="rounded-2xl border border-white/15 bg-white/5 px-6 py-4">
            <div className="text-xs font-semibold uppercase tracking-widest text-slate-400">Код комнаты</div>
            <div className="mt-1 font-display text-4xl font-extrabold tracking-[0.3em] text-cyan-200">{roomCode}</div>
          </div>
          <div className="rounded-2xl border border-white/10 bg-white/5 px-5 py-4 text-sm text-slate-300">
            <div className="font-semibold text-white">{state.mode === "team" ? "Командная игра" : "Каждый за себя"}</div>
            <div className="mt-1">
              {state.rounds.length > 0 ? `${state.rounds.length} раунд(ов) · ${totalQuestions} вопрос(ов)` : "Ведущий ещё собирает вопросы"}
            </div>
          </div>
        </div>

        <div className="mt-7">
          <div className="mb-3 flex items-center gap-2 text-sm font-semibold uppercase tracking-widest text-slate-400">
            <Users className="h-4 w-4" /> Участники ({state.mode === "team" ? state.teams.length : state.players.length})
          </div>
          <div className="flex max-h-40 flex-wrap gap-2 overflow-hidden">
            {state.mode === "team"
              ? state.teams.map((team) => (
                  <motion.span
                    key={team.id}
                    initial={{ opacity: 0, scale: 0.85 }}
                    animate={{ opacity: 1, scale: 1 }}
                    className="flex items-center gap-2 rounded-2xl border border-white/10 bg-white/5 px-4 py-2 text-base font-semibold text-white"
                  >
                    <span className="h-3 w-3 rounded-full" style={{ backgroundColor: team.color }} />
                    {team.name}
                  </motion.span>
                ))
              : state.players.map((player) => (
                  <motion.span
                    key={player.id}
                    initial={{ opacity: 0, scale: 0.85 }}
                    animate={{ opacity: 1, scale: 1 }}
                    className="rounded-2xl border border-white/10 bg-white/5 px-4 py-2 text-base font-semibold text-white"
                  >
                    {player.name}
                  </motion.span>
                ))}
            {state.players.length === 0 && (
              <span className="pulse-soft rounded-2xl border border-dashed border-white/20 px-5 py-2 text-base text-slate-400">
                Ждём первых игроков...
              </span>
            )}
          </div>
        </div>
      </motion.div>

      <motion.div initial={{ opacity: 0, x: 18 }} animate={{ opacity: 1, x: 0 }} className="flex items-center justify-center gap-5">
        <QrCard value={playUrl} label="Войти в игру" hint="Вход и свои вопросы" size={205} />
        {botUrl ? (
          <QrCard value={botUrl} label="Заполнить анкету" hint="Личный раунд через Telegram-бота" size={205} />
        ) : (
          <QrCard value={surveyUrl} label="Заполнить анкету" hint="Веб-анкета в браузере — без Telegram" size={205} />
        )}
      </motion.div>
    </div>
  );
}

function QuestionView({ state, sound }: { state: GameState; sound: boolean }) {
  const question = state.question!;
  const isBuzzer = question.question_type === "buzzer";
  const isWager = question.is_wager;
  // В «Ва-банке» до старта вопроса экран видит только тему и счётчик ставок.
  const hiddenWager = question.hidden;
  const wagerTheme = question.round_title || categoryLabel(question.round_category || "") || "На удачу";
  const wagerProgress = state.wager.total > 0 ? Math.min(100, (state.wager.submitted_count / state.wager.total) * 100) : 0;
  const revealed = state.phase === "REVEAL";
  const showMediaAutoPlay = state.phase === "ANSWERING";
  const totalMs = question.time_limit_sec * 1000;
  const timerPhase = state.phase === "QUESTION_PREVIEW" || state.phase === "PAUSED";
  const correctOption = question.correct_option_index;

  return (
    <div className="relative flex min-h-0 flex-1 flex-col gap-4">
      <div className="flex shrink-0 items-center gap-4">
        <div className="flex items-center gap-2 rounded-2xl border border-white/10 bg-white/5 px-4 py-2 text-sm font-semibold text-slate-200">
          Вопрос {question.number} из {question.total}
          <span className="text-slate-500">·</span>
          {isWager ? (
            <span className="flex items-center gap-1.5 text-amber-200">
              <Coins className="h-4 w-4" /> Ва-банк
            </span>
          ) : (
            <span className="text-cyan-200">{question.points} баллов</span>
          )}
        </div>
        {timerPhase ? (
          <div className="flex-1">
            <TimerBar
              timerKey={`${question.instance_id}-${state.phase}`}
              remainingMs={state.phase === "QUESTION_PREVIEW" ? totalMs : state.timer.remaining_ms}
              totalMs={totalMs}
              frozen
              showNumber
            />
          </div>
        ) : (
          <div className="flex-1">
            <TimerBar
              timerKey={`${question.instance_id}-${state.phase}`}
              remainingMs={state.timer.remaining_ms}
              totalMs={totalMs}
              frozen={state.timer.frozen}
              onTick={sound ? playTick : undefined}
              showNumber
            />
          </div>
        )}
        {hiddenWager && <Badge tone="gold">Ва-банк · ставки</Badge>}
        {state.phase === "QUESTION_PREVIEW" && !isWager && <Badge tone="amber">Готовимся</Badge>}
        {state.phase === "REVEAL" && <Badge tone="green">Правильный ответ</Badge>}
        {state.phase === "PAUSED" && (
          <Badge tone="amber">
            <Pause className="h-3.5 w-3.5" /> Пауза
          </Badge>
        )}
      </div>

      <div className="flex min-h-0 flex-1 flex-col gap-4">
        {question.is_personal && (
          <div className="gold-violet flex shrink-0 items-center justify-between gap-4 rounded-2xl border px-5 py-3">
            <div className="flex items-center gap-3">
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-yellow-300/20 text-yellow-100">
                <Sparkles className="h-5 w-5" />
              </span>
              <div>
                <div className="font-display text-sm font-bold uppercase tracking-wider text-yellow-100">Личный раунд</div>
                <div className="text-sm text-yellow-50/80">Вопрос про {question.target_display_name}</div>
              </div>
            </div>
            <div className="text-2xl">🕵️</div>
          </div>
        )}

        <div className="glass-strong shrink-0 rounded-3xl px-7 py-5">
          <div className="flex items-start justify-between gap-4">
            <div className="min-w-0 flex-1">
              <div className="mb-1 text-xs font-semibold uppercase tracking-widest text-cyan-200/80">
                {hiddenWager
                  ? `Ва-банк · тема вопроса`
                  : `${categoryLabel(question.round_category || "")} · ${
                      isWager
                        ? "Ва-банк · финальная ставка"
                        : isBuzzer
                          ? "Кто быстрее?"
                          : question.question_type === "speed_choice"
                            ? "На скорость"
                            : "Выбери ответ"
                    }`}
              </div>
              <h1 className="font-display text-[clamp(1.6rem,2.9vw,2.9rem)] font-bold leading-tight text-white [overflow-wrap:anywhere]">
                {hiddenWager ? `Тема: ${wagerTheme}` : question.text || "—"}
              </h1>
            </div>
            {!hiddenWager && question.media_type !== "none" && question.media_url && (
              <div className="w-[30%] max-w-sm shrink-0">
                <MediaPlayer
                  mediaType={question.media_type}
                  mediaUrl={question.media_url}
                  autoPlay={showMediaAutoPlay}
                  className="max-h-[30vh] overflow-hidden"
                />
              </div>
            )}
          </div>
        </div>

        {hiddenWager ? (
          <div className="flex min-h-0 flex-1 flex-col items-center justify-center">
            <motion.div
              initial={{ opacity: 0, scale: 0.94 }}
              animate={{ opacity: 1, scale: 1 }}
              className="w-full max-w-4xl rounded-[2rem] border border-amber-300/35 bg-amber-400/10 p-8 text-center"
            >
              <div className="text-5xl">💰</div>
              <div className="mt-3 text-sm font-semibold uppercase tracking-[0.3em] text-amber-200">Ва-банк</div>
              <div className="mt-2 font-display text-[clamp(1.8rem,3.6vw,3.4rem)] font-extrabold leading-tight text-white">
                Игроки делают ставки
              </div>
              <div className="mt-3 text-lg text-slate-200">
                До показа вопроса все видят только тему. Верный ответ прибавит ставку, неверный — вычтет.
              </div>
              <div className="mx-auto mt-6 max-w-xl">
                <div className="flex items-center justify-between text-sm font-semibold text-amber-100">
                  <span>Ставки сделали</span>
                  <span className="font-display text-xl">
                    {state.wager.submitted_count} / {state.wager.total}
                  </span>
                </div>
                <div className="mt-2 h-3 overflow-hidden rounded-full bg-white/10">
                  <motion.div
                    className="h-full rounded-full bg-gradient-to-r from-amber-400 to-orange-500"
                    animate={{ width: `${wagerProgress}%` }}
                    transition={{ duration: 0.35 }}
                  />
                </div>
              </div>
            </motion.div>
          </div>
        ) : isBuzzer ? (
          <div className="flex min-h-0 flex-1 flex-col items-center justify-center">
            {state.phase === "BUZZER_LOCKED" || revealed ? (
              <motion.div
                initial={{ opacity: 0, scale: 0.94 }}
                animate={{ opacity: 1, scale: 1 }}
                className={cn(
                  "w-full max-w-4xl rounded-[2rem] border p-8 text-center",
                  revealed ? "border-emerald-300/35 bg-emerald-500/10" : "border-fuchsia-300/35 bg-fuchsia-500/10",
                )}
              >
                {revealed ? (
                  <>
                    <div className="text-sm font-semibold uppercase tracking-[0.3em] text-emerald-200">Правильный ответ</div>
                    <div className="mt-3 font-display text-[clamp(2rem,4.4vw,4.5rem)] font-extrabold leading-tight text-white">
                      {question.correct_answer_text || "—"}
                    </div>
                  </>
                ) : (
                  <>
                    <div className="text-6xl">⚡</div>
                    <div className="mt-4 text-sm font-semibold uppercase tracking-[0.3em] text-fuchsia-200">BUZZ!</div>
                    <div className="mt-2 font-display text-[clamp(2.2rem,4.8vw,5rem)] font-extrabold leading-tight text-white">
                      {state.buzzer.winner_name}
                    </div>
                    <div className="mt-3 text-lg text-slate-300">Отвечает первым. Ведущий решает: засчитать или нет.</div>
                  </>
                )}
              </motion.div>
            ) : (
              <div className="flex flex-col items-center text-center">
                <motion.div
                  animate={{ scale: [1, 1.06, 1], opacity: [0.75, 1, 0.75] }}
                  transition={{ duration: 1.6, repeat: Infinity }}
                  className="flex h-40 w-40 items-center justify-center rounded-full border-2 border-fuchsia-300/40 bg-gradient-to-br from-rose-500/25 to-fuchsia-600/20 text-6xl"
                >
                  ⚡
                </motion.div>
                <div className="mt-5 font-display text-3xl font-extrabold text-white">
                  {state.phase === "QUESTION_PREVIEW" ? "Приготовьтесь..." : state.phase === "PAUSED" ? "Пауза" : "Жмём BUZZ на телефонах!"}
                </div>
                <div className="mt-2 text-lg text-slate-400">
                  {state.phase === "ANSWERING" ? "Кто первый нажал — тот отвечает вслух" : "Ведущий скоро запустит вопрос"}
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className="grid min-h-0 flex-1 grid-cols-2 grid-rows-2 gap-3">
            {(question.options || []).map((option, index) => {
              const results = state.results || [];
              const selectedByCount = results.filter((r) => r.selected_option_index === index).length;
              return (
                <AnswerButton
                  key={index}
                  index={index}
                  text={option}
                  revealed={revealed}
                  correct={revealed && correctOption === index}
                  disabled
                  className="h-full min-h-0 !text-[clamp(1.05rem,1.75vw,1.8rem)]"
                />
              );
            })}
          </div>
        )}
      </div>

      {!isBuzzer && revealed && state.results && state.results.length > 0 && (
        <div className="absolute right-4 top-[4.2rem] flex max-w-[46%] flex-wrap justify-end gap-1.5">
          {state.results.slice(0, 8).map((result) => (
            <span
              key={`${result.player_id}-${result.team_id ?? 0}`}
              className={cn(
                "rounded-full border px-2.5 py-1 text-xs font-semibold",
                result.points_awarded > 0
                  ? "border-emerald-300/35 bg-emerald-500/15 text-emerald-100"
                  : result.points_awarded < 0
                    ? "border-rose-400/35 bg-rose-500/15 text-rose-100"
                    : "border-white/10 bg-slate-900/70 text-slate-300",
              )}
            >
              {result.team_name || result.player_name}:{" "}
              {question.is_wager
                ? result.points_awarded > 0
                  ? `+${formatScore(result.points_awarded)}`
                  : result.points_awarded < 0
                    ? `−${formatScore(Math.abs(result.points_awarded))}`
                    : "0"
                : result.is_correct
                  ? `+${formatScore(result.points_awarded)}`
                  : "мимо"}
            </span>
          ))}
        </div>
      )}

      {state.phase === "PAUSED" && (
        <div className="absolute inset-0 z-20 flex items-center justify-center rounded-3xl bg-slate-950/70 backdrop-blur-sm">
          <div className="text-center">
            <div className="text-6xl">⏸</div>
            <div className="mt-3 font-display text-4xl font-extrabold text-white">Пауза</div>
            <div className="mt-2 text-slate-300">Ведущий скоро продолжит игру</div>
          </div>
        </div>
      )}
    </div>
  );
}

function RoundResultsView({ state }: { state: GameState }) {
  const entries = state.leaderboard;
  const half = Math.ceil(entries.length / 2);
  const left = entries.slice(0, half);
  const right = entries.slice(half);
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="mb-4 text-center">
        <Badge tone="blue">Раунд завершён</Badge>
        <h1 className="mt-3 font-display text-5xl font-extrabold text-white">{state.round?.title || "Итоги раунда"}</h1>
        <p className="mt-1 text-lg text-slate-400">Промежуточная таблица лидеров</p>
      </div>
      <div className="grid min-h-0 flex-1 grid-cols-2 gap-6 overflow-hidden">
        <Leaderboard entries={left} />
        {right.length > 0 && <Leaderboard entries={right} />}
      </div>
    </div>
  );
}

function FinishedView({ state }: { state: GameState }) {
  const winner = state.leaderboard[0];
  const rest = state.leaderboard.slice(3, 11);
  const half = Math.ceil(rest.length / 2);
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="mb-2 flex items-center justify-between gap-4">
        <div>
          <Badge tone="gold">
            <Crown className="h-3.5 w-3.5" /> Финал
          </Badge>
          <h1 className="mt-2 font-display text-4xl font-extrabold text-white">
            {winner ? `Победитель — ${winner.name}!` : "Игра завершена"}
          </h1>
        </div>
        <div className="flex items-center gap-2 rounded-2xl border border-white/10 bg-white/5 px-4 py-2 text-sm text-slate-300">
          <Trophy className="h-4 w-4 text-yellow-300" /> {state.mode === "team" ? "Лучшая команда вечера" : "Лучший игрок вечера"}
        </div>
      </div>
      <div className="flex min-h-0 flex-1 flex-col justify-center">
        <Podium entries={state.leaderboard} />
        {rest.length > 0 && (
          <div className="mt-4 grid grid-cols-2 gap-3">
            <div className="space-y-2">
              {rest.slice(0, half).map((entry) => (
                <div key={entry.id} className="flex items-center gap-3 rounded-xl border border-white/10 bg-white/5 px-3 py-2">
                  <span className="w-7 text-center font-display text-sm font-bold text-slate-400">{entry.rank}</span>
                  <span className="min-w-0 flex-1 truncate text-sm font-semibold text-white">{entry.name}</span>
                  <span className="font-display text-sm font-bold text-slate-200">{formatScore(entry.score)}</span>
                </div>
              ))}
            </div>
            <div className="space-y-2">
              {rest.slice(half).map((entry) => (
                <div key={entry.id} className="flex items-center gap-3 rounded-xl border border-white/10 bg-white/5 px-3 py-2">
                  <span className="w-7 text-center font-display text-sm font-bold text-slate-400">{entry.rank}</span>
                  <span className="min-w-0 flex-1 truncate text-sm font-semibold text-white">{entry.name}</span>
                  <span className="font-display text-sm font-bold text-slate-200">{formatScore(entry.score)}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
