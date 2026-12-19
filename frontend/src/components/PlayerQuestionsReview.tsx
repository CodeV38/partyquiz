import { useCallback, useEffect, useState } from "react";
import { ListChecks, RefreshCw } from "lucide-react";
import { api } from "../api";
import type { PlayerQuestion, RoomInfo } from "../types";
import { GlassCard } from "./ui/GlassCard";

export function PlayerQuestionsReview({ code, token, onBuilt }: { code: string; token: string; onBuilt?: (room: RoomInfo) => void }) {
  const [items, setItems] = useState<PlayerQuestion[]>([]);
  const [selected, setSelected] = useState<number[]>([]);
  const [expanded, setExpanded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const load = useCallback(async () => {
    try {
      const rows = await api.playerQuestions(code, token);
      setItems(rows);
      setSelected(ids => ids.filter(id => rows.some(q => q.id === id && !q.included)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось загрузить вопросы");
    }
  }, [code, token]);

  useEffect(() => {
    void load();
    const timer = window.setInterval(load, 3000);
    return () => window.clearInterval(timer);
  }, [load]);

  async function build() {
    setBusy(true);
    setError("");
    try {
      const result = await api.buildPlayerRound(code, token, selected);
      setNotice(`Раунд добавлен: ${result.questions_count} вопросов`);
      setSelected([]);
      onBuilt?.(result.room);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось собрать раунд");
    } finally {
      setBusy(false);
    }
  }

  const pending = items.filter(item => !item.included);
  return <GlassCard className="p-4">
    <div className="flex items-center justify-between gap-3">
      <div className="min-w-0">
        <h2 className="flex items-center gap-2 font-display text-sm font-bold text-white"><ListChecks className="h-5 w-5 text-cyan-300" /> Вопросы от игроков</h2>
        <p className="mt-1 text-xs text-slate-400">На рассмотрении: {pending.length} · в игре: {items.length - pending.length}</p>
      </div>
      <button type="button" onClick={() => void load()} aria-label="Обновить вопросы игроков" className="rounded-xl border border-white/10 p-2 text-slate-200"><RefreshCw className="h-4 w-4" /></button>
    </div>
    <button type="button" onClick={() => setExpanded(!expanded)} className="mt-3 min-h-12 w-full rounded-xl border border-cyan-400/25 bg-cyan-400/10 text-sm font-bold text-cyan-100">
      {expanded ? "Свернуть вопросы" : "Посмотреть и выбрать вопросы"}
    </button>
    {expanded && <div className="mt-3 space-y-3">
      {!pending.length && <p className="text-sm text-slate-400">Пока нет новых вопросов. Пригласите игроков по QR-коду.</p>}
      {!!pending.length && <button type="button" onClick={() => setSelected(pending.slice(0, 50).map(q => q.id))} className="text-sm text-cyan-200">Выбрать все (до 50)</button>}
      <div className="max-h-96 space-y-2 overflow-y-auto">
        {pending.map(item => (
          <label key={item.id} className="flex cursor-pointer items-start gap-3 rounded-xl border border-white/10 bg-white/5 p-3">
            <input type="checkbox" checked={selected.includes(item.id)} disabled={busy || (!selected.includes(item.id) && selected.length >= 50)}
              onChange={() => setSelected(ids => ids.includes(item.id) ? ids.filter(id => id !== item.id) : [...ids, item.id])}
              className="mt-1 h-5 w-5 shrink-0 accent-cyan-400" />
            <span className="min-w-0 break-words">
              <span className="block text-xs text-slate-400">{item.player_name}</span>
              <span className="block text-sm font-semibold text-white">{item.text}</span>
              <span className="mt-1 block text-sm text-emerald-200">{item.correct_answer_text}</span>
            </span>
          </label>
        ))}
      </div>
      <button type="button" disabled={busy || !selected.length} onClick={build}
        className="min-h-12 w-full rounded-xl bg-gradient-to-r from-blue-500 to-fuchsia-500 px-3 font-semibold text-white disabled:opacity-40">
        Собрать раунд ({selected.length})
      </button>
    </div>}
    {notice && <p role="status" className="mt-2 text-sm text-emerald-200">{notice}</p>}
    {error && <p role="alert" className="mt-2 text-sm text-rose-200">{error}</p>}
  </GlassCard>;
}
