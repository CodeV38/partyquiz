import { FormEvent, useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { motion } from "framer-motion";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  ChevronRight,
  ClipboardList,
  Clock3,
  Loader2,
  LockKeyhole,
  Send,
  Sparkles,
  UserRound,
} from "lucide-react";
import { api, ApiError } from "../api";
import { Badge } from "../components/ui/Badge";
import { GlassCard } from "../components/ui/GlassCard";
import { plural } from "../lib/utils";
import type { SurveyPublicInfo, SurveySubmitResult } from "../types";

const SURVEY_CATEGORY_LABELS: Record<string, string> = {
  games: "Игры",
  movies: "Фильмы",
  series: "Сериалы",
  cartoons: "Мультфильмы",
  color: "Цвет",
  food: "Еда",
  city: "Город",
  superpower: "Суперспособность",
  habit: "Привычка",
  music: "Музыка",
  drink: "Напиток",
  book: "Книга",
  talent: "Талант",
  dream: "Мечта детства",
};

function getSurveyClientId(code: string): string {
  const key = `pq_survey_client_${code}`;
  try {
    let value = localStorage.getItem(key);
    if (!value) {
      value =
        typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
          ? crypto.randomUUID()
          : `web-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
      localStorage.setItem(key, value);
    }
    return value;
  } catch {
    return `web-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
  }
}

export function SurveyPage() {
  const { roomCode: rawCode } = useParams();
  const roomCode = (rawCode || "").toUpperCase();
  const clientId = useMemo(() => (roomCode ? getSurveyClientId(roomCode) : ""), [roomCode]);

  const [info, setInfo] = useState<SurveyPublicInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [answers, setAnswers] = useState<Record<number, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [saved, setSaved] = useState<SurveySubmitResult | null>(null);

  useEffect(() => {
    if (!roomCode) {
      setLoading(false);
      setLoadError("Не указан код комнаты");
      return;
    }
    let cancelled = false;
    setLoading(true);
    setLoadError(null);
    api
      .getSurvey(roomCode, clientId)
      .then((data) => {
        if (cancelled) return;
        setInfo(data);
        setName(data.existing_display_name || "");
        const prefilled: Record<number, string> = {};
        data.existing_answers.forEach((item) => {
          prefilled[item.survey_question_id] = item.answer_text;
        });
        setAnswers(prefilled);
      })
      .catch((err) => {
        if (cancelled) return;
        setLoadError(err instanceof ApiError ? err.message : "Не удалось загрузить анкету");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [roomCode, clientId]);

  const answeredCount = useMemo(() => {
    if (!info) return 0;
    return info.questions.filter((q) => (answers[q.id] || "").trim().length > 0).length;
  }, [info, answers]);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!info) return;
    const cleanName = name.trim();
    if (!cleanName) {
      setSubmitError("Напиши своё имя — оно появится в вопросах личного раунда.");
      return;
    }
    const payloadAnswers = info.questions
      .map((q) => ({ survey_question_id: q.id, answer_text: (answers[q.id] || "").trim() }))
      .filter((item) => item.answer_text.length > 0);
    if (payloadAnswers.length === 0) {
      setSubmitError("Ответь хотя бы на один вопрос анкеты.");
      return;
    }
    setSubmitting(true);
    setSubmitError(null);
    try {
      const result = await api.submitSurvey(roomCode, {
        client_id: clientId,
        display_name: cleanName,
        answers: payloadAnswers,
      });
      setSaved(result);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setSubmitError(err instanceof ApiError ? err.message : "Не удалось сохранить анкету");
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <SurveyShell roomCode={roomCode}>
        <div className="flex flex-1 flex-col items-center justify-center gap-3 py-20 text-center text-slate-300">
          <div className="h-10 w-10 animate-spin rounded-full border-2 border-white/15 border-t-cyan-300" />
          <div className="font-display text-sm font-semibold">Загружаем анкету...</div>
        </div>
      </SurveyShell>
    );
  }

  if (loadError || !info) {
    return (
      <SurveyShell roomCode={roomCode}>
        <GlassCard className="mt-8 p-6 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-rose-500/15 text-rose-200">
            <AlertTriangle className="h-6 w-6" />
          </div>
          <h1 className="mt-4 font-display text-2xl font-bold text-white">Анкета недоступна</h1>
          <p className="mt-2 text-sm leading-relaxed text-slate-300">
            {loadError || "Комната не найдена. Проверьте код или откройте ссылку заново."}
          </p>
          <Link
            to="/"
            className="mt-5 inline-flex min-h-[48px] w-full items-center justify-center rounded-xl border border-white/10 bg-white/5 px-4 py-3 text-sm font-semibold text-slate-200 transition hover:bg-white/10"
          >
            На главную
          </Link>
        </GlassCard>
      </SurveyShell>
    );
  }

  if (saved) {
    return (
      <SurveyShell roomCode={roomCode} title={info.room_title}>
        <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} className="mt-6">
          <GlassCard glow className="p-6 text-center">
            <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-emerald-500/15 text-emerald-300">
              <CheckCircle2 className="h-9 w-9" />
            </div>
            <div className="mt-4 flex justify-center">
              <Badge tone="green">Анкета сохранена</Badge>
            </div>
            <h1 className="mt-3 font-display text-2xl font-extrabold text-white">Спасибо, {saved.display_name}!</h1>
            <p className="mt-2 text-sm leading-relaxed text-slate-300">
              Сохранено{" "}
              <b className="text-white">
                {saved.responses_count} {plural(saved.responses_count, "ответ", "ответа", "ответов")}
              </b>
              . Они станут основой секретного личного раунда — остальные игроки не увидят твои ответы, пока не придёт время раскрытия.
            </p>
            <div className="mt-5 space-y-2">
              <Link
                to={`/play/${roomCode}`}
                className="flex min-h-[52px] w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-cyan-500 to-blue-600 px-5 py-3.5 font-display text-sm font-bold text-white shadow-[0_0_30px_rgba(59,130,246,0.35)] transition hover:brightness-110"
              >
                Перейти к игре <ChevronRight className="h-4 w-4" />
              </Link>
              <button
                type="button"
                onClick={() => setSaved(null)}
                className="flex min-h-[48px] w-full items-center justify-center gap-2 rounded-2xl border border-white/10 bg-white/5 px-5 py-3 text-sm font-semibold text-slate-200 transition hover:bg-white/10"
              >
                Изменить ответы
              </button>
            </div>
            <p className="mt-4 text-xs text-slate-500">Пока игра в лобби, анкету можно менять сколько угодно.</p>
          </GlassCard>
        </motion.div>
      </SurveyShell>
    );
  }

  if (info.status !== "lobby") {
    return (
      <SurveyShell roomCode={roomCode} title={info.room_title}>
        <GlassCard className="mt-8 p-6 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-amber-500/15 text-amber-200">
            <Clock3 className="h-6 w-6" />
          </div>
          <h1 className="mt-4 font-display text-2xl font-bold text-white">Игра уже началась</h1>
          <p className="mt-2 text-sm leading-relaxed text-slate-300">
            Анкета для комнаты «{info.room_title}» больше не принимается. Если ты уже в игре — открой свой экран игрока.
          </p>
          <Link
            to={`/play/${roomCode}`}
            className="mt-5 flex min-h-[52px] w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-cyan-500 to-blue-600 px-5 py-3.5 font-display text-sm font-bold text-white"
          >
            Перейти к игре <ChevronRight className="h-4 w-4" />
          </Link>
        </GlassCard>
      </SurveyShell>
    );
  }

  return (
    <SurveyShell roomCode={roomCode} title={info.room_title}>
      <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} className="space-y-4">
        <GlassCard glow className="p-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-cyan-200">
            <Sparkles className="h-4 w-4" /> Секретная анкета
          </div>
          <h1 className="mt-2 font-display text-2xl font-extrabold leading-snug text-white [overflow-wrap:anywhere]">
            {info.room_title}
          </h1>
          <p className="mt-2 text-sm leading-relaxed text-slate-300">
            Ответь на вопросы о себе — ведущий превратит их в вопросы личного раунда. Правильные ответы и чужие анкеты не
            раскрываются другим игрокам.
          </p>
          <div className="mt-4 flex items-start gap-2 rounded-xl border border-white/10 bg-white/5 px-3 py-2.5 text-xs leading-relaxed text-slate-300">
            <LockKeyhole className="mt-0.5 h-4 w-4 shrink-0 text-cyan-300" />
            <span>Без Telegram и установки приложений — просто заполни форму в браузере телефона.</span>
          </div>
        </GlassCard>

        <form onSubmit={submit} className="space-y-4">
          <GlassCard className="p-4">
            <label className="block">
              <span className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-400">
                Твоё имя в игре
              </span>
              <div className="relative">
                <UserRound className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-500" />
                <input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  maxLength={80}
                  placeholder="Как тебя зовут?"
                  autoComplete="name"
                  className="min-h-[52px] w-full rounded-xl border border-white/10 bg-slate-950/50 py-3 pl-11 pr-4 text-base text-white outline-none focus:border-cyan-400/60 focus:ring-2 focus:ring-cyan-400/20"
                />
              </div>
              <span className="mt-1.5 block text-[11px] leading-snug text-slate-500">
                Лучше указать то же имя, под которым зайдёшь в игру.
              </span>
            </label>
          </GlassCard>

          <div className="flex items-center justify-between gap-2 px-1">
            <span className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
              <ClipboardList className="h-4 w-4" /> Вопросы анкеты
            </span>
            <span className="shrink-0 text-xs text-slate-400">
              Заполнено <b className="text-cyan-200">{answeredCount}</b> из {info.questions.length}
            </span>
          </div>

          <div className="space-y-3">
            {info.questions.map((question, index) => (
              <GlassCard key={question.id} className="p-4">
                <label className="block">
                  <div className="flex items-start gap-3">
                    <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-cyan-400/15 font-display text-xs font-bold text-cyan-200">
                      {index + 1}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="mb-1 inline-flex rounded-full border border-white/10 bg-white/5 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-400">
                        {SURVEY_CATEGORY_LABELS[question.category] || question.category}
                      </div>
                      <div className="text-sm font-semibold leading-snug text-white [overflow-wrap:anywhere]">
                        {question.prompt_for_bot}
                      </div>
                    </div>
                  </div>
                  <textarea
                    value={answers[question.id] || ""}
                    onChange={(e) => setAnswers((prev) => ({ ...prev, [question.id]: e.target.value }))}
                    rows={2}
                    maxLength={500}
                    placeholder="Твой ответ (можно пропустить)"
                    className="mt-3 w-full resize-none rounded-xl border border-white/10 bg-slate-950/50 px-3.5 py-3 text-base leading-relaxed text-white outline-none placeholder:text-slate-500 focus:border-cyan-400/60 focus:ring-2 focus:ring-cyan-400/20"
                  />
                </label>
              </GlassCard>
            ))}
          </div>

          {submitError && (
            <div className="flex items-start gap-2 rounded-2xl border border-rose-400/35 bg-rose-500/10 px-4 py-3 text-sm text-rose-100">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{submitError}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="flex min-h-[56px] w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-cyan-500 to-blue-600 px-5 py-4 font-display text-base font-bold text-white shadow-[0_0_30px_rgba(59,130,246,0.35)] transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {submitting ? <Loader2 className="h-5 w-5 animate-spin" /> : <Send className="h-5 w-5" />}
            {submitting ? "Отправляем..." : "Отправить анкету"}
          </button>
          <p className="pb-2 text-center text-xs leading-relaxed text-slate-500">
            Вопросы можно пропускать — но чем больше ответов, тем интереснее личный раунд.
          </p>
        </form>
      </motion.div>
    </SurveyShell>
  );
}

function SurveyShell({
  roomCode,
  title,
  children,
}: {
  roomCode: string;
  title?: string;
  children: React.ReactNode;
}) {
  return (
    <main className="relative mx-auto flex min-h-[100dvh] w-full max-w-xl flex-col overflow-x-hidden px-4 pb-[max(1.5rem,env(safe-area-inset-bottom))] pt-5">
      <header className="mb-4 flex items-center justify-between gap-3">
        <Link
          to="/"
          className="flex min-h-[40px] items-center gap-1.5 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs font-semibold text-slate-300 transition hover:bg-white/10"
        >
          <ArrowLeft className="h-4 w-4" /> Главная
        </Link>
        <div className="min-w-0 text-right">
          {title && <div className="truncate text-[11px] text-slate-400">{title}</div>}
          <div className="rounded-xl border border-white/10 bg-white/5 px-2.5 py-1.5 font-display text-xs font-bold tracking-wider text-slate-200">
            {roomCode || "—"}
          </div>
        </div>
      </header>
      {children}
    </main>
  );
}
