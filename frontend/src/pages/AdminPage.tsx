import { FormEvent, useEffect, useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { KeyRound, LayoutGrid, ListChecks, LockKeyhole, Settings2 } from "lucide-react";
import { api, getAdminToken, setAdminToken } from "../api";
import type { AppConfig } from "../types";
import { BankTab } from "../components/admin/BankTab";
import { BuilderTab } from "../components/admin/BuilderTab";
import { GlassCard } from "../components/ui/GlassCard";

export function AdminPage({ tab }: { tab: "builder" | "bank" }) {
  const navigate = useNavigate();
  const [config, setConfig] = useState<AppConfig | null>(null);
  const [savedToken, setSavedToken] = useState(getAdminToken());
  const [tokenInput, setTokenInput] = useState(getAdminToken());
  const [showToken, setShowToken] = useState(false);
  const [tokenVersion, setTokenVersion] = useState(0);

  useEffect(() => {
    api.getConfig().then(setConfig).catch(() => undefined);
  }, []);

  const saveToken = (event: FormEvent) => {
    event.preventDefault();
    const token = tokenInput.trim();
    setAdminToken(token);
    setSavedToken(token);
    setTokenVersion((v) => v + 1);
    setShowToken(false);
  };

  const requiresToken = Boolean(config?.admin_required) && !savedToken;

  return (
    <main className="min-h-[100dvh] w-full px-4 py-5 md:px-8">
      <div className="mx-auto w-full max-w-7xl">
        <header className="mb-5 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => navigate("/")}
              className="flex h-10 w-10 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-500 to-fuchsia-500 shadow-[0_0_28px_rgba(59,130,246,0.35)]"
              title="На главную"
            >
              <Settings2 className="h-5 w-5 text-white" />
            </button>
            <div>
              <div className="font-display text-lg font-extrabold text-white">PartyQuiz · Админка</div>
              <div className="text-xs text-slate-400">Конструктор игр и библиотека вопросов</div>
            </div>
          </div>

          <nav className="flex items-center gap-1.5 rounded-2xl border border-white/10 bg-white/5 p-1.5">
            <NavLink
              to="/admin/builder"
              className={({ isActive }) =>
                `flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition ${
                  isActive || tab === "builder" ? "bg-blue-500 text-white shadow-lg shadow-blue-500/20" : "text-slate-300 hover:bg-white/5"
                }`
              }
            >
              <LayoutGrid className="h-4 w-4" /> Конструктор игры
            </NavLink>
            <NavLink
              to="/admin/bank"
              className={({ isActive }) =>
                `flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition ${
                  isActive || tab === "bank" ? "bg-blue-500 text-white shadow-lg shadow-blue-500/20" : "text-slate-300 hover:bg-white/5"
                }`
              }
            >
              <ListChecks className="h-4 w-4" /> База вопросов
            </NavLink>
          </nav>

          <div className="flex items-center gap-2">
            <Link to="/" className="rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-sm font-semibold text-slate-300 transition hover:bg-white/10">
              На главную
            </Link>
            <button
              type="button"
              onClick={() => setShowToken((v) => !v)}
              className="flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs font-semibold text-slate-300 transition hover:bg-white/10"
              title="Токен администратора"
            >
              <KeyRound className="h-4 w-4" /> {savedToken ? "Токен задан" : "Токен админа"}
            </button>
          </div>
        </header>

        {showToken && (
          <GlassCard className="mb-5 p-4">
            <form onSubmit={saveToken} className="flex flex-wrap items-end gap-3">
              <label className="min-w-[240px] flex-1">
                <span className="mb-1.5 block text-xs text-slate-400">
                  Токен администратора (X-Admin-Token). Оставьте пустым, если ADMIN_TOKEN не задан в .env.
                </span>
                <input
                  type="password"
                  value={tokenInput}
                  onChange={(e) => setTokenInput(e.target.value)}
                  placeholder="ADMIN_TOKEN из .env"
                  className="w-full rounded-xl border border-white/10 bg-slate-950/60 px-3 py-2.5 text-sm text-white outline-none focus:border-blue-400/50"
                />
              </label>
              <button type="submit" className="rounded-xl bg-blue-500 px-4 py-2.5 text-sm font-bold text-white">
                Сохранить токен
              </button>
              <button
                type="button"
                onClick={() => {
                  setAdminToken("");
                  setSavedToken("");
                  setTokenInput("");
                  setTokenVersion((v) => v + 1);
                }}
                className="rounded-xl border border-white/10 bg-white/5 px-4 py-2.5 text-sm font-semibold text-slate-300"
              >
                Очистить
              </button>
            </form>
          </GlassCard>
        )}

        {requiresToken ? (
          <div className="mx-auto mt-16 max-w-md">
            <GlassCard glow className="p-6 text-center">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-500/15 text-blue-200">
                <LockKeyhole className="h-6 w-6" />
              </div>
              <h1 className="mt-4 font-display text-2xl font-bold text-white">Нужен токен администратора</h1>
              <p className="mt-2 text-sm leading-relaxed text-slate-300">
                В `.env` задан `ADMIN_TOKEN`. Введите его, чтобы управлять библиотекой вопросов и комнатами.
              </p>
              <form onSubmit={saveToken} className="mt-5 space-y-3 text-left">
                <input
                  type="password"
                  value={tokenInput}
                  onChange={(e) => setTokenInput(e.target.value)}
                  placeholder="ADMIN_TOKEN"
                  autoFocus
                  className="w-full rounded-xl border border-white/10 bg-slate-950/60 px-3 py-3 text-sm text-white outline-none focus:border-blue-400/50"
                />
                <button type="submit" disabled={!tokenInput.trim()} className="w-full rounded-xl bg-gradient-to-r from-blue-500 to-fuchsia-500 px-4 py-3 font-display text-sm font-bold text-white disabled:opacity-50">
                  Войти в админку
                </button>
              </form>
            </GlassCard>
          </div>
        ) : tab === "bank" ? (
          <BankTab key={`bank-${tokenVersion}`} />
        ) : (
          <BuilderTab key={`builder-${tokenVersion}`} />
        )}
      </div>
    </main>
  );
}
