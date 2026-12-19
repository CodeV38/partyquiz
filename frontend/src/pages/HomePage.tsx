import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowRight, Gamepad2, KeyRound, Play, Plus, Sparkles, Users } from "lucide-react";
import { api, ApiError } from "../api";
import { GlassCard } from "../components/ui/GlassCard";
import { saveHostToken } from "../lib/utils";

export function HomePage() {
  const navigate = useNavigate();
  const [title, setTitle] = useState("Пятничный квиз");
  const [mode, setMode] = useState<"solo" | "team">("solo");
  const [allowSelfAnswer, setAllowSelfAnswer] = useState(false);
  const [joinCode, setJoinCode] = useState("");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const createGame = async (event: FormEvent) => {
    event.preventDefault();
    setCreating(true);
    setError(null);
    try {
      const created = await api.createRoom({
        title: title.trim() || "PartyQuiz",
        mode,
        allow_self_answer: allowSelfAnswer,
      });
      saveHostToken(created.room.code, created.host_token);
      localStorage.setItem("pq_admin_room", created.room.code);
      navigate(`/admin/builder?room=${created.room.code}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось создать комнату");
    } finally {
      setCreating(false);
    }
  };

  const rehearse = async () => {
    setCreating(true);
    setError(null);
    try {
      const { room, host_token } = await api.rehearse();
      saveHostToken(room.code, host_token);
      navigate(`/host/${room.code}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось запустить репетицию");
    } finally {
      setCreating(false);
    }
  };

  const joinGame = (event: FormEvent) => {
    event.preventDefault();
    const code = joinCode.trim().toUpperCase();
    if (!code) {
      setError("Введите код комнаты");
      return;
    }
    navigate(`/play/${code}`);
  };

  return (
    <main className="relative mx-auto flex min-h-[100dvh] w-full max-w-6xl flex-col overflow-x-clip px-4 py-8 md:px-8 md:py-12">
      <div className="pointer-events-none absolute -left-32 top-10 h-72 w-72 rounded-full bg-blue-500/20 blur-3xl" />
      <div className="pointer-events-none absolute -right-24 top-40 h-80 w-80 rounded-full bg-fuchsia-500/15 blur-3xl" />

      <header className="relative flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-500 to-fuchsia-500 shadow-[0_0_35px_rgba(59,130,246,0.5)]">
            <Gamepad2 className="h-6 w-6 text-white" />
          </div>
          <div>
            <div className="font-display text-xl font-extrabold tracking-tight text-white neon-text">PartyQuiz</div>
            <div className="text-xs text-slate-400">квиз для своих</div>
          </div>
        </div>
        <button
          type="button"
          onClick={() => navigate("/admin")}
          className="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-sm font-semibold text-slate-200 transition hover:bg-white/10"
        >
          Админка
        </button>
      </header>

      <section className="relative mt-12 grid flex-1 items-center gap-10 lg:grid-cols-[1.1fr_0.9fr]">
        <motion.div initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.45 }}>
          <div className="inline-flex items-center gap-2 rounded-full border border-cyan-300/25 bg-cyan-400/10 px-3 py-1.5 text-xs font-semibold text-cyan-100">
            <Sparkles className="h-4 w-4" />
            Вечеринка, телевизор и телефоны друзей
          </div>
          <h1 className="mt-5 font-display text-4xl font-extrabold leading-[1.08] tracking-tight text-white md:text-6xl">
            Твой квиз.
            <br />
            <span className="bg-gradient-to-r from-cyan-300 via-blue-300 to-fuchsia-300 bg-clip-text text-transparent">
              Твоя компания.
            </span>
          </h1>
          <p className="mt-5 max-w-xl text-base leading-relaxed text-slate-300 md:text-lg">
            Собери игру из готовых вопросов, покажи QR-код на большом экране и управляй с телефона.
            А секретный личный раунд из Telegram-анкет устроит настоящий сюрприз друзьям.
          </p>
          <button type="button" disabled={creating} onClick={rehearse}
            className="mt-6 flex w-full items-center gap-4 rounded-2xl border border-cyan-300/30 bg-cyan-400/10 p-4 text-left transition hover:bg-cyan-400/20 disabled:opacity-50">
            <Play className="h-6 w-6 text-cyan-200" />
            <span className="flex-1"><strong className="font-display text-sm text-cyan-100">Репетиция с ботами</strong>
              <span className="mt-1 block text-sm text-slate-300">4 вопроса · 3 бота · без подготовки</span>
            </span>
            <ArrowRight className="h-5 w-5 text-cyan-200" />
          </button>
          <div className="mt-6 flex flex-wrap gap-3 text-sm text-slate-300">
            <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5">📺 Экран на ТВ</span>
            <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5">📱 Пульт ведущего</span>
            <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5">⚡ BUZZ на скорость</span>
            <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5">🕵️ Личный раунд</span>
          </div>
        </motion.div>

        <div className="flex flex-col gap-5">
          <GlassCard glow className="p-6">
            <div className="mb-4 flex items-center gap-2 text-sm font-semibold text-slate-200">
              <Plus className="h-4 w-4 text-cyan-300" />
              Создать новую игру
            </div>
            <form onSubmit={createGame} className="space-y-4">
              <label className="block">
                <span className="mb-1.5 block text-xs font-medium text-slate-400">Название игры</span>
                <input
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  maxLength={120}
                  className="w-full rounded-xl border border-white/10 bg-slate-950/45 px-4 py-3 text-white outline-none transition placeholder:text-slate-500 focus:border-blue-400/60 focus:ring-2 focus:ring-blue-400/20"
                  placeholder="Например, пятничный квиз"
                />
              </label>
              <div>
                <span className="mb-1.5 block text-xs font-medium text-slate-400">Режим</span>
                <div className="grid grid-cols-2 gap-2 rounded-xl border border-white/10 bg-slate-950/35 p-1.5">
                  {(
                    [
                      { value: "solo", label: "Каждый за себя", icon: Play },
                      { value: "team", label: "Команды", icon: Users },
                    ] as const
                  ).map((item) => (
                    <button
                      key={item.value}
                      type="button"
                      onClick={() => setMode(item.value)}
                      className={`flex items-center justify-center gap-2 rounded-lg px-3 py-2.5 text-sm font-semibold transition ${
                        mode === item.value ? "bg-blue-500 text-white shadow-lg shadow-blue-500/20" : "text-slate-300 hover:bg-white/5"
                      }`}
                    >
                      <item.icon className="h-4 w-4" />
                      {item.label}
                    </button>
                  ))}
                </div>
              </div>
              <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-white/10 bg-slate-950/25 p-3 text-sm text-slate-300">
                <input
                  type="checkbox"
                  checked={allowSelfAnswer}
                  onChange={(e) => setAllowSelfAnswer(e.target.checked)}
                  className="mt-0.5 h-4 w-4 accent-blue-500"
                />
                <span>
                  Разрешить отвечать на собственный личный вопрос
                  <span className="mt-0.5 block text-xs text-slate-500">По умолчанию герой вопроса становится наблюдателем</span>
                </span>
              </label>
              <button
                type="submit"
                disabled={creating}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-500 to-fuchsia-500 px-5 py-3.5 font-display text-sm font-bold text-white shadow-[0_0_35px_rgba(99,102,241,0.35)] transition hover:brightness-110 disabled:cursor-wait disabled:opacity-60"
              >
                {creating ? "Создаём..." : "Создать игру"}
                <ArrowRight className="h-4 w-4" />
              </button>
            </form>
          </GlassCard>

          <GlassCard className="p-6">
            <div className="mb-4 flex items-center gap-2 text-sm font-semibold text-slate-200">
              <KeyRound className="h-4 w-4 text-fuchsia-300" />
              Войти игроком по коду
            </div>
            <form onSubmit={joinGame} className="flex gap-2">
              <input
                value={joinCode}
                onChange={(e) => setJoinCode(e.target.value.toUpperCase())}
                maxLength={12}
                placeholder="ABC12"
                className="min-w-0 flex-1 rounded-xl border border-white/10 bg-slate-950/45 px-4 py-3 text-center font-display text-lg font-bold tracking-[0.25em] text-white outline-none transition placeholder:text-slate-600 focus:border-fuchsia-400/60 focus:ring-2 focus:ring-fuchsia-400/20"
              />
              <button
                type="submit"
                className="shrink-0 rounded-xl border border-fuchsia-400/30 bg-fuchsia-500/15 px-4 py-3 text-sm font-bold text-fuchsia-100 transition hover:bg-fuchsia-500/25"
              >
                Войти
              </button>
            </form>
            <p className="mt-3 text-xs leading-relaxed text-slate-500">
              Игроки также могут отсканировать QR-код с экрана ведущего — регистрация не нужна.
            </p>
          </GlassCard>
        </div>
      </section>

      {error && (
        <div className="fixed inset-x-4 bottom-4 z-50 mx-auto max-w-lg rounded-2xl border border-rose-400/30 bg-rose-950/90 px-4 py-3 text-center text-sm text-rose-100 shadow-2xl">
          {error}
        </div>
      )}
    </main>
  );
}
