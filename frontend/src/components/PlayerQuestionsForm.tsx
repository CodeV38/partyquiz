import { FormEvent, useEffect, useState } from "react";
import { CheckCircle2, Plus } from "lucide-react";
import { api } from "../api";
import type { PlayerQuestion } from "../types";
import { GlassCard } from "./ui/GlassCard";

export function PlayerQuestionsForm({ code, token }: { code: string; token: string }) {
  const [expanded, setExpanded] = useState(true);
  const [text, setText] = useState("");
  const [answer, setAnswer] = useState("");
  const [items, setItems] = useState<PlayerQuestion[]>([]);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.myPlayerQuestions(code, token).then(setItems).catch(err => setError(err.message));
  }, [code, token]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setSending(true);
    setError("");
    try {
      const saved = await api.proposePlayerQuestion(code, token, { text, correct_answer_text: answer });
      setItems(previous => [...previous, saved]);
      setText("");
      setAnswer("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось отправить вопрос");
    } finally {
      setSending(false);
    }
  }

  return <GlassCard className="p-4">
    <div className="flex items-start justify-between gap-2">
      <div>
        <h2 className="font-display text-lg font-bold text-white">Предложи свой вопрос</h2>
        <p className="mt-1 text-xs text-slate-400">Ведущий выберет вопросы для общей игры.</p>
      </div>
      <span className="shrink-0 rounded-xl bg-cyan-400/10 px-2 py-1 text-xs text-cyan-200">{items.length}/10</span>
    </div>
    {expanded ? (
      <form className="mt-3 space-y-3" onSubmit={submit}>
        <label className="block text-sm text-slate-200">Вопрос
          <textarea maxLength={400} rows={2} required value={text} onChange={e => setText(e.target.value)}
            placeholder="Например, какой город был столицей Руси?"
            className="mt-1 w-full resize-y rounded-xl border border-white/10 bg-slate-950/60 p-3 text-white outline-none focus:border-cyan-400" />
        </label>
        <label className="block text-sm text-slate-200">Правильный ответ
          <input maxLength={200} required value={answer} onChange={e => setAnswer(e.target.value)}
            placeholder="Напиши правильный ответ"
            className="mt-1 min-h-12 w-full rounded-xl border border-white/10 bg-slate-950/60 px-3 text-white outline-none focus:border-cyan-400" />
        </label>
        <button type="submit" disabled={sending || items.length >= 10 || text.trim().length < 3 || !answer.trim()}
          className="flex min-h-14 w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-500 to-fuchsia-500 px-3 font-semibold text-white disabled:opacity-40">
          <Plus className="h-5 w-5" /> {sending ? "Отправляем…" : "Отправить вопрос"}
        </button>
        <button type="button" onClick={() => setExpanded(false)} className="min-h-12 w-full rounded-xl border border-white/10 text-sm text-slate-300">
          {items.length ? "Готово, жду игру" : "Пропустить, жду игру"}
        </button>
      </form>
    ) : <button type="button" onClick={() => setExpanded(true)} className="mt-3 min-h-14 w-full rounded-xl border border-cyan-400/30 bg-cyan-400/10 font-semibold text-cyan-100">Добавить вопрос</button>}
    {items.length > 0 && <div role="status" className="mt-3 flex items-center gap-2 text-sm text-emerald-200">
      <CheckCircle2 className="h-4 w-4" /> Отправлено вопросов: {items.length}
    </div>}
    {error && <p role="alert" className="mt-2 text-sm text-rose-200">{error}</p>}
  </GlassCard>;
}
