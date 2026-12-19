import { FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Coins,
  Download,
  Edit3,
  ImageIcon,
  Loader2,
  Music2,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { api, ApiError } from "../../api";
import type { BankQuestion, BankQuestionInput, ImportReport, MusicItem } from "../../types";
import { Badge } from "../ui/Badge";
import { GlassCard } from "../ui/GlassCard";
import { IMPORTED_PACK_SEARCH, ImportedPackShortcut } from "./ImportedPackShortcut";
import {
  CATEGORY_LABELS,
  DIFFICULTY_LABELS,
  QUESTION_TYPE_LABELS,
  categoryLabel,
  mediaUrl,
} from "../../lib/utils";

const CATEGORIES = ["movies", "cartoons", "series", "music", "games", "general", "custom"];
const DIFFICULTIES = ["easy", "medium", "hard"];
const QUESTION_TYPES = ["multiple_choice", "speed_choice", "buzzer"];
const MEDIA_TYPES = ["none", "image", "audio"];
const SOURCES = [
  ["seed", "Seed"],
  ["manual", "Вручную"],
  ["siq_import", ".siq"],
  ["api_import", "JSON/CSV"],
  ["ai_generated", "AI"],
];

interface FormState {
  id?: number;
  text: string;
  category: string;
  subcategory: string;
  difficulty: "easy" | "medium" | "hard";
  question_type: "multiple_choice" | "speed_choice" | "buzzer";
  media_type: "none" | "image" | "audio";
  media_url: string;
  options: string[];
  correct_option_index: number;
  correct_answer_text: string;
  is_wager: boolean;
}

function emptyForm(): FormState {
  return {
    text: "",
    category: "general",
    subcategory: "",
    difficulty: "medium",
    question_type: "multiple_choice",
    media_type: "none",
    media_url: "",
    options: ["", "", "", ""],
    correct_option_index: 0,
    correct_answer_text: "",
    is_wager: false,
  };
}

function fromBank(q: BankQuestion): FormState {
  return {
    id: q.id,
    text: q.text,
    category: q.category,
    subcategory: q.subcategory || "",
    difficulty: q.difficulty,
    question_type: q.question_type,
    media_type: q.media_type,
    media_url: q.media_url || "",
    options: q.options && q.options.length === 4 ? q.options : ["", "", "", ""],
    correct_option_index: q.correct_option_index ?? 0,
    correct_answer_text: q.correct_answer_text || "",
    is_wager: Boolean(q.is_wager) && q.question_type !== "buzzer",
  };
}

export function BankTab() {
  const [category, setCategory] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [mediaType, setMediaType] = useState("");
  const [source, setSource] = useState("");
  const [questionType, setQuestionType] = useState("");
  const [onlyUnplayed, setOnlyUnplayed] = useState(false);
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState("newest");
  const [items, setItems] = useState<BankQuestion[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [editor, setEditor] = useState<{ initial: FormState; key: number } | null>(null);

  // Импорт
  const [siqCategory, setSiqCategory] = useState("custom");
  const [siqDifficulty, setSiqDifficulty] = useState("medium");
  const [importing, setImporting] = useState<string | null>(null);
  const [report, setReport] = useState<ImportReport | null>(null);
  const jsonInputRef = useRef<HTMLInputElement | null>(null);
  const csvInputRef = useRef<HTMLInputElement | null>(null);
  const siqInputRef = useRef<HTMLInputElement | null>(null);

  // Музыка
  const [musicQuery, setMusicQuery] = useState("");
  const [musicItems, setMusicItems] = useState<MusicItem[]>([]);
  const [musicLoading, setMusicLoading] = useState(false);
  const [musicError, setMusicError] = useState<string | null>(null);

  // AI
  const [aiTopic, setAiTopic] = useState("");
  const [aiDifficulty, setAiDifficulty] = useState("medium");
  const [aiCategory, setAiCategory] = useState("custom");
  const [aiCount, setAiCount] = useState(5);
  const [aiLoading, setAiLoading] = useState(false);
  const [aiError, setAiError] = useState<string | null>(null);
  const [aiPreview, setAiPreview] = useState<BankQuestionInput[]>([]);
  const [aiSaving, setAiSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.listBank({
        category: category || undefined,
        difficulty: difficulty || undefined,
        media_type: mediaType || undefined,
        source: source || undefined,
        question_type: questionType || undefined,
        only_unplayed: onlyUnplayed || undefined,
        search: search.trim() || undefined,
        sort,
        limit: 150,
      });
      setItems(data.items);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось загрузить банк вопросов");
    } finally {
      setLoading(false);
    }
  }, [category, difficulty, mediaType, source, questionType, onlyUnplayed, search, sort]);

  useEffect(() => {
    const timer = window.setTimeout(load, 250);
    return () => window.clearTimeout(timer);
  }, [load]);

  const openCreate = (initial?: Partial<FormState>) => {
    setEditor({ initial: { ...emptyForm(), ...initial }, key: Date.now() });
  };

  const removeQuestion = async (q: BankQuestion) => {
    if (!window.confirm(`Удалить вопрос «${q.text.slice(0, 60)}»?`)) return;
    try {
      await api.deleteBankQuestion(q.id);
      setNotice("Вопрос удалён");
      load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось удалить вопрос");
    }
  };

  const handleImport = async (kind: "json" | "csv" | "siq", file: File | undefined) => {
    if (!file) return;
    setImporting(kind);
    setReport(null);
    setError(null);
    try {
      const result =
        kind === "json"
          ? await api.importJson(file)
          : kind === "csv"
            ? await api.importCsv(file)
            : await api.importSiq(file, siqCategory, siqDifficulty);
      setReport(result);
      setNotice(`Импорт завершён: добавлено ${result.added}, пропущено ${result.skipped}`);
      load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ошибка импорта");
    } finally {
      setImporting(null);
      if (jsonInputRef.current) jsonInputRef.current.value = "";
      if (csvInputRef.current) csvInputRef.current.value = "";
      if (siqInputRef.current) siqInputRef.current.value = "";
    }
  };

  const searchMusic = async (event: FormEvent) => {
    event.preventDefault();
    if (!musicQuery.trim()) return;
    setMusicLoading(true);
    setMusicError(null);
    try {
      const data = await api.musicSearch(musicQuery.trim());
      setMusicItems(data.items);
      if (data.items.length === 0) setMusicError("Ничего не найдено. Попробуйте другой запрос.");
    } catch (err) {
      setMusicError(err instanceof ApiError ? err.message : "Ошибка поиска музыки");
    } finally {
      setMusicLoading(false);
    }
  };

  const pickTrack = (item: MusicItem) => {
    if (!item.preview_url) return;
    const otherArtists = Array.from(
      new Set(musicItems.map((m) => m.artist).filter((artist) => artist && artist !== item.artist)),
    ).slice(0, 3);
    const options = [item.artist, ...otherArtists, "", "", ""].slice(0, 4);
    openCreate({
      text: "Кто исполняет этот музыкальный фрагмент?",
      category: "music",
      difficulty: "medium",
      question_type: "speed_choice",
      media_type: "audio",
      media_url: item.preview_url,
      options,
      correct_option_index: 0,
      correct_answer_text: item.artist,
    });
  };

  const generateAi = async (event: FormEvent) => {
    event.preventDefault();
    if (!aiTopic.trim()) return;
    setAiLoading(true);
    setAiError(null);
    setAiPreview([]);
    try {
      const result = await api.generateAi({
        topic: aiTopic.trim(),
        difficulty: aiDifficulty,
        category: aiCategory,
        count: aiCount,
      });
      setAiPreview(result.items);
    } catch (err) {
      setAiError(err instanceof ApiError ? err.message : "Ошибка AI-генерации");
    } finally {
      setAiLoading(false);
    }
  };

  const saveAiPreview = async () => {
    if (aiPreview.length === 0) return;
    setAiSaving(true);
    setAiError(null);
    try {
      let saved = 0;
      for (const item of aiPreview) {
        await api.createBankQuestion({
          ...item,
          category: item.category || aiCategory,
          difficulty: item.difficulty || aiDifficulty,
        });
        saved += 1;
      }
      setAiPreview([]);
      setNotice(`Сохранено AI-вопросов: ${saved}`);
      load();
    } catch (err) {
      setAiError(err instanceof ApiError ? err.message : "Не удалось сохранить вопросы");
    } finally {
      setAiSaving(false);
    }
  };

  const activeFilters = useMemo(
    () => [category, difficulty, mediaType, source, questionType, onlyUnplayed ? "только новые" : "", search.trim()].filter(Boolean).length,
    [category, difficulty, mediaType, source, questionType, onlyUnplayed, search],
  );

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
          >
            ✕
          </button>
        </div>
      )}

      <GlassCard className="p-4">
        <div className="mb-3"><ImportedPackShortcut onClick={() => {
          setCategory(""); setDifficulty(""); setMediaType(""); setSource(""); setQuestionType("");
          setOnlyUnplayed(false); setSearch(IMPORTED_PACK_SEARCH);
        }} /></div>
        <div className="grid gap-2 md:grid-cols-3 xl:grid-cols-8">
          <div className="relative md:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Поиск по тексту..."
              className="w-full rounded-xl border border-white/10 bg-slate-950/60 py-2.5 pl-9 pr-3 text-sm text-white outline-none focus:border-blue-400/50"
            />
          </div>
          <select value={category} onChange={(e) => setCategory(e.target.value)} className="rounded-xl border border-white/10 bg-slate-950/70 px-3 py-2.5 text-sm text-white outline-none">
            <option value="">Категория</option>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {CATEGORY_LABELS[c] || c}
              </option>
            ))}
          </select>
          <select value={difficulty} onChange={(e) => setDifficulty(e.target.value)} className="rounded-xl border border-white/10 bg-slate-950/70 px-3 py-2.5 text-sm text-white outline-none">
            <option value="">Сложность</option>
            {DIFFICULTIES.map((d) => (
              <option key={d} value={d}>
                {DIFFICULTY_LABELS[d]}
              </option>
            ))}
          </select>
          <select value={questionType} onChange={(e) => setQuestionType(e.target.value)} className="rounded-xl border border-white/10 bg-slate-950/70 px-3 py-2.5 text-sm text-white outline-none">
            <option value="">Механика</option>
            {QUESTION_TYPES.map((t) => (
              <option key={t} value={t}>
                {QUESTION_TYPE_LABELS[t]}
              </option>
            ))}
          </select>
          <select value={mediaType} onChange={(e) => setMediaType(e.target.value)} className="rounded-xl border border-white/10 bg-slate-950/70 px-3 py-2.5 text-sm text-white outline-none">
            <option value="">Медиа</option>
            <option value="none">Без медиа</option>
            <option value="image">Картинка</option>
            <option value="audio">Аудио</option>
          </select>
          <select value={source} onChange={(e) => setSource(e.target.value)} className="rounded-xl border border-white/10 bg-slate-950/70 px-3 py-2.5 text-sm text-white outline-none">
            <option value="">Источник</option>
            {SOURCES.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
          <div className="flex items-center gap-2">
            <select value={sort} onChange={(e) => setSort(e.target.value)} className="min-w-0 flex-1 rounded-xl border border-white/10 bg-slate-950/70 px-2 py-2.5 text-sm text-white outline-none">
              <option value="newest">Новые</option>
              <option value="oldest">Старые</option>
              <option value="times_played">Реже игравшие</option>
              <option value="text">По алфавиту</option>
            </select>
            <button type="button" onClick={load} className="rounded-xl border border-white/10 bg-white/5 p-2.5 text-slate-300" title="Обновить">
              <RefreshCw className="h-4 w-4" />
            </button>
          </div>
        </div>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-300">
            <input type="checkbox" checked={onlyUnplayed} onChange={(e) => setOnlyUnplayed(e.target.checked)} className="h-4 w-4 accent-cyan-500" />
            Только несыгранные
          </label>
          <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
            <span>
              Найдено: <b className="text-white">{total}</b> {activeFilters > 0 ? `(фильтров: ${activeFilters})` : ""}
            </span>
            <button
              type="button"
              onClick={() => openCreate()}
              className="ml-2 flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-blue-500 to-fuchsia-500 px-3.5 py-2 text-sm font-bold text-white"
            >
              <Plus className="h-4 w-4" /> Добавить вопрос
            </button>
          </div>
        </div>
      </GlassCard>

      <div className="grid gap-5 xl:grid-cols-[1.35fr_0.65fr]">
        <GlassCard className="p-4">
          {loading && items.length === 0 ? (
            <div className="p-10 text-center text-sm text-slate-400">Загружаем вопросы...</div>
          ) : items.length === 0 ? (
            <div className="p-10 text-center text-sm text-slate-400">Вопросы не найдены. Измените фильтры или добавьте новые.</div>
          ) : (
            <div className="space-y-2">
              {items.map((q) => (
                <div key={q.id} className="rounded-2xl border border-white/10 bg-white/5 p-4">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Badge tone="blue">{categoryLabel(q.category)}</Badge>
                        <Badge tone={q.difficulty === "easy" ? "green" : q.difficulty === "hard" ? "red" : "amber"}>{DIFFICULTY_LABELS[q.difficulty]}</Badge>
                        <Badge tone="violet">{QUESTION_TYPE_LABELS[q.question_type]}</Badge>
                        {q.is_wager && (
                          <Badge tone="gold">
                            <Coins className="h-3 w-3" /> Ва-банк
                          </Badge>
                        )}
                        {q.media_type !== "none" && (
                          <Badge tone="slate">
                            {q.media_type === "image" ? <ImageIcon className="h-3 w-3" /> : <Music2 className="h-3 w-3" />}
                            {q.media_type === "image" ? "картинка" : "аудио"}
                          </Badge>
                        )}
                        <Badge tone="slate">{q.source}</Badge>
                        <span className="text-[11px] text-slate-500">играли: {q.times_played}</span>
                      </div>
                      <div className="mt-2.5 text-sm font-semibold leading-snug text-white [overflow-wrap:anywhere]">{q.text}</div>
                      {q.options && q.correct_option_index !== null && (
                        <div className="mt-2 text-xs text-slate-400">
                          Ответ: <span className="text-emerald-200">{q.options[q.correct_option_index]}</span>
                          <span className="mx-1.5 text-slate-600">·</span>
                          {q.options.map((opt, idx) => (
                            <span key={idx} className={idx === q.correct_option_index ? "font-semibold text-emerald-200" : ""}>
                              {String.fromCharCode(65 + idx)}. {opt}
                              {idx < 3 ? "  " : ""}
                            </span>
                          ))}
                        </div>
                      )}
                      {q.question_type === "buzzer" && q.correct_answer_text && (
                        <div className="mt-2 text-xs text-slate-400">
                          Ответ: <span className="text-emerald-200">{q.correct_answer_text}</span>
                        </div>
                      )}
                      {q.media_url && q.media_type !== "none" && (
                        <div className="mt-2">
                          {q.media_type === "image" ? (
                            <img src={mediaUrl(q.media_url)} alt="Медиа" className="max-h-24 rounded-xl border border-white/10 object-contain" />
                          ) : (
                            <audio controls preload="none" src={mediaUrl(q.media_url)} className="h-8 max-w-full" />
                          )}
                        </div>
                      )}
                    </div>
                    <div className="flex shrink-0 gap-1">
                      <button
                        type="button"
                        onClick={() => setEditor({ initial: fromBank(q), key: Date.now() })}
                        className="rounded-lg border border-white/10 bg-white/5 p-2 text-slate-300 hover:bg-white/10"
                        title="Редактировать"
                      >
                        <Edit3 className="h-4 w-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => removeQuestion(q)}
                        className="rounded-lg border border-rose-400/20 bg-rose-500/10 p-2 text-rose-300 hover:bg-rose-500/20"
                        title="Удалить"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </GlassCard>

        <div className="space-y-5">
          <GlassCard className="p-5">
            <div className="mb-3 flex items-center gap-2 font-display text-base font-bold text-white">
              <Upload className="h-5 w-5 text-cyan-300" /> Импорт паков
            </div>
            <div className="space-y-3">
              <div className="grid grid-cols-2 gap-2">
                <label className="block">
                  <span className="mb-1 block text-[11px] text-slate-400">Категория .siq</span>
                  <select value={siqCategory} onChange={(e) => setSiqCategory(e.target.value)} className="w-full rounded-xl border border-white/10 bg-slate-950/70 px-2 py-2 text-xs text-white outline-none">
                    {CATEGORIES.map((c) => (
                      <option key={c} value={c}>
                        {CATEGORY_LABELS[c] || c}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block">
                  <span className="mb-1 block text-[11px] text-slate-400">Сложность .siq</span>
                  <select value={siqDifficulty} onChange={(e) => setSiqDifficulty(e.target.value)} className="w-full rounded-xl border border-white/10 bg-slate-950/70 px-2 py-2 text-xs text-white outline-none">
                    {DIFFICULTIES.map((d) => (
                      <option key={d} value={d}>
                        {DIFFICULTY_LABELS[d]}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <input ref={siqInputRef} type="file" accept=".siq,.zip" className="hidden" onChange={(e) => handleImport("siq", e.target.files?.[0])} />
              <button
                type="button"
                disabled={importing !== null}
                onClick={() => siqInputRef.current?.click()}
                className="flex w-full items-center justify-between rounded-xl border border-blue-400/25 bg-blue-500/10 px-4 py-3 text-sm font-semibold text-blue-100 transition hover:bg-blue-500/20 disabled:opacity-50"
              >
                <span className="flex items-center gap-2">
                  {importing === "siq" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
                  Загрузить .siq архив
                </span>
                <span className="text-[11px] text-blue-200/70">SIGame</span>
              </button>
              <input ref={jsonInputRef} type="file" accept=".json,application/json" className="hidden" onChange={(e) => handleImport("json", e.target.files?.[0])} />
              <button
                type="button"
                disabled={importing !== null}
                onClick={() => jsonInputRef.current?.click()}
                className="flex w-full items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-4 py-2.5 text-sm font-semibold text-slate-200 transition hover:bg-white/10 disabled:opacity-50"
              >
                {importing === "json" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
                Импорт JSON-пака
              </button>
              <input ref={csvInputRef} type="file" accept=".csv,text/csv" className="hidden" onChange={(e) => handleImport("csv", e.target.files?.[0])} />
              <button
                type="button"
                disabled={importing !== null}
                onClick={() => csvInputRef.current?.click()}
                className="flex w-full items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-4 py-2.5 text-sm font-semibold text-slate-200 transition hover:bg-white/10 disabled:opacity-50"
              >
                {importing === "csv" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
                Импорт CSV
              </button>
              {report && (
                <div className="rounded-xl border border-white/10 bg-slate-950/40 p-3 text-xs text-slate-300">
                  <div className="flex gap-3">
                    <span className="text-emerald-300">Добавлено: {report.added}</span>
                    <span className="text-amber-300">Пропущено: {report.skipped}</span>
                  </div>
                  {report.errors.length > 0 && (
                    <ul className="mt-2 list-disc space-y-1 pl-4 text-rose-200/90">
                      {report.errors.slice(0, 6).map((err, idx) => (
                        <li key={idx}>{err}</li>
                      ))}
                      {report.errors.length > 6 && <li>…и ещё {report.errors.length - 6}</li>}
                    </ul>
                  )}
                </div>
              )}
            </div>
          </GlassCard>

          <GlassCard className="p-5">
            <div className="mb-3 flex items-center gap-2 font-display text-base font-bold text-white">
              <Sparkles className="h-5 w-5 text-violet-300" /> AI-генератор
            </div>
            <form onSubmit={generateAi} className="space-y-3">
              <input
                value={aiTopic}
                onChange={(e) => setAiTopic(e.target.value)}
                placeholder="Тема: например, космос или мемы"
                className="w-full rounded-xl border border-white/10 bg-slate-950/60 px-3 py-2.5 text-sm text-white outline-none focus:border-violet-400/50"
              />
              <div className="grid grid-cols-3 gap-2">
                <select value={aiCategory} onChange={(e) => setAiCategory(e.target.value)} className="rounded-xl border border-white/10 bg-slate-950/70 px-2 py-2 text-xs text-white outline-none">
                  {CATEGORIES.map((c) => (
                    <option key={c} value={c}>
                      {CATEGORY_LABELS[c] || c}
                    </option>
                  ))}
                </select>
                <select value={aiDifficulty} onChange={(e) => setAiDifficulty(e.target.value)} className="rounded-xl border border-white/10 bg-slate-950/70 px-2 py-2 text-xs text-white outline-none">
                  {DIFFICULTIES.map((d) => (
                    <option key={d} value={d}>
                      {DIFFICULTY_LABELS[d]}
                    </option>
                  ))}
                </select>
                <input
                  type="number"
                  min={1}
                  max={15}
                  value={aiCount}
                  onChange={(e) => setAiCount(Math.max(1, Math.min(15, Number(e.target.value) || 1)))}
                  className="rounded-xl border border-white/10 bg-slate-950/70 px-2 py-2 text-xs text-white outline-none"
                />
              </div>
              <button
                type="submit"
                disabled={aiLoading || !aiTopic.trim()}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-violet-500 to-fuchsia-500 px-4 py-2.5 text-sm font-bold text-white disabled:opacity-50"
              >
                {aiLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                {aiLoading ? "Генерируем..." : "Сгенерировать вопросы"}
              </button>
            </form>
            {aiError && <div className="mt-3 rounded-xl border border-amber-400/30 bg-amber-500/10 p-3 text-xs text-amber-100">{aiError}</div>}
            {aiPreview.length > 0 && (
              <div className="mt-3 space-y-2">
                <div className="text-xs font-semibold uppercase tracking-wide text-slate-400">Предпросмотр: {aiPreview.length}</div>
                <div className="scrollbar-thin max-h-64 space-y-2 overflow-y-auto pr-1">
                  {aiPreview.map((item, idx) => (
                    <div key={idx} className="rounded-xl border border-white/10 bg-white/5 p-3 text-xs">
                      <div className="font-semibold text-white">{item.text}</div>
                      <ol className="mt-1 list-decimal pl-4 text-slate-300">
                        {(item.options || []).map((opt, oi) => (
                          <li key={oi} className={oi === item.correct_option_index ? "text-emerald-200" : ""}>
                            {opt}
                          </li>
                        ))}
                      </ol>
                    </div>
                  ))}
                </div>
                <button
                  type="button"
                  disabled={aiSaving}
                  onClick={saveAiPreview}
                  className="w-full rounded-xl bg-emerald-500/90 px-4 py-2.5 text-sm font-bold text-slate-950 disabled:opacity-50"
                >
                  {aiSaving ? "Сохраняем..." : `Сохранить в банк (${aiPreview.length})`}
                </button>
              </div>
            )}
          </GlassCard>
        </div>
      </div>

      <GlassCard className="p-5">
        <div className="mb-3 flex items-center gap-2 font-display text-base font-bold text-white">
          <Music2 className="h-5 w-5 text-fuchsia-300" /> Поиск музыки через iTunes
        </div>
        <form onSubmit={searchMusic} className="flex flex-wrap gap-2">
          <input
            value={musicQuery}
            onChange={(e) => setMusicQuery(e.target.value)}
            placeholder="Исполнитель или название трека"
            className="min-w-[220px] flex-1 rounded-xl border border-white/10 bg-slate-950/60 px-4 py-2.5 text-sm text-white outline-none focus:border-fuchsia-400/50"
          />
          <button
            type="submit"
            disabled={musicLoading || !musicQuery.trim()}
            className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-fuchsia-500 to-rose-500 px-5 py-2.5 text-sm font-bold text-white disabled:opacity-50"
          >
            {musicLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
            Найти
          </button>
        </form>
        {musicError && <div className="mt-3 rounded-xl border border-amber-400/30 bg-amber-500/10 p-3 text-xs text-amber-100">{musicError}</div>}
        {musicItems.length > 0 && (
          <div className="mt-4 grid gap-2 md:grid-cols-2">
            {musicItems.map((item, idx) => (
              <div key={`${item.track_name}-${idx}`} className="flex items-center gap-3 rounded-2xl border border-white/10 bg-white/5 p-3">
                {item.artwork_url ? (
                  <img src={item.artwork_url} alt="" className="h-14 w-14 shrink-0 rounded-xl object-cover" />
                ) : (
                  <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-xl bg-fuchsia-500/15 text-fuchsia-200">
                    <Music2 className="h-6 w-6" />
                  </div>
                )}
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm font-semibold text-white">{item.track_name}</div>
                  <div className="truncate text-xs text-slate-400">{item.artist}</div>
                  {item.preview_url && <audio controls preload="none" src={item.preview_url} className="mt-1.5 h-8 w-full max-w-[280px]" />}
                </div>
                <button
                  type="button"
                  disabled={!item.preview_url}
                  onClick={() => pickTrack(item)}
                  className="shrink-0 rounded-xl border border-fuchsia-400/30 bg-fuchsia-500/15 px-3 py-2 text-xs font-semibold text-fuchsia-100 disabled:opacity-40"
                >
                  В вопрос
                </button>
              </div>
            ))}
          </div>
        )}
      </GlassCard>

      {editor && (
        <QuestionEditor
          key={editor.key}
          initial={editor.initial}
          onClose={() => setEditor(null)}
          onSaved={() => {
            setEditor(null);
            setNotice("Вопрос сохранён");
            load();
          }}
        />
      )}
    </div>
  );
}

function QuestionEditor({
  initial,
  onClose,
  onSaved,
}: {
  initial: FormState;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [form, setForm] = useState<FormState>(initial);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const isChoice = form.question_type !== "buzzer";

  const setOption = (index: number, value: string) => {
    setForm((prev) => {
      const options = [...prev.options];
      options[index] = value;
      return { ...prev, options };
    });
  };

  const upload = async (file: File | undefined) => {
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      const result = await api.uploadMedia(file);
      const mediaType = file.type.startsWith("image/") ? "image" : "audio";
      setForm((prev) => ({ ...prev, media_url: result.url, media_type: mediaType }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось загрузить медиа");
    } finally {
      setUploading(false);
    }
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const payload: BankQuestionInput = {
        text: form.text.trim(),
        category: form.category,
        subcategory: form.subcategory.trim() || null,
        difficulty: form.difficulty,
        question_type: form.question_type,
        media_type: form.media_url ? form.media_type : "none",
        media_url: form.media_url.trim() || null,
        options: isChoice ? form.options.map((o) => o.trim()) : null,
        correct_option_index: isChoice ? form.correct_option_index : null,
        correct_answer_text: isChoice ? form.options[form.correct_option_index]?.trim() || null : form.correct_answer_text.trim() || null,
        is_wager: isChoice && form.is_wager,
      };
      if (form.id) await api.updateBankQuestion(form.id, payload);
      else await api.createBankQuestion(payload);
      onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось сохранить вопрос");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-slate-950/80 p-4 backdrop-blur-sm">
      <GlassCard className="my-6 w-full max-w-2xl border-white/15 bg-slate-950/95 p-6">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="font-display text-xl font-bold text-white">{form.id ? "Редактировать вопрос" : "Новый вопрос"}</h2>
          <button type="button" onClick={onClose} className="rounded-xl border border-white/10 bg-white/5 p-2 text-slate-300">
            <X className="h-4 w-4" />
          </button>
        </div>
        <form onSubmit={submit} className="space-y-4">
          <label className="block">
            <span className="mb-1.5 block text-xs font-medium text-slate-400">Текст вопроса</span>
            <textarea
              value={form.text}
              onChange={(e) => setForm({ ...form, text: e.target.value })}
              rows={3}
              required
              className="w-full rounded-xl border border-white/10 bg-slate-950/60 px-3 py-2.5 text-sm text-white outline-none focus:border-blue-400/50"
            />
          </label>

          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <label className="block">
              <span className="mb-1.5 block text-xs font-medium text-slate-400">Категория</span>
              <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} className="w-full rounded-xl border border-white/10 bg-slate-950/70 px-2 py-2.5 text-sm text-white outline-none">
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {CATEGORY_LABELS[c] || c}
                  </option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="mb-1.5 block text-xs font-medium text-slate-400">Сложность</span>
              <select value={form.difficulty} onChange={(e) => setForm({ ...form, difficulty: e.target.value as FormState["difficulty"] })} className="w-full rounded-xl border border-white/10 bg-slate-950/70 px-2 py-2.5 text-sm text-white outline-none">
                {DIFFICULTIES.map((d) => (
                  <option key={d} value={d}>
                    {DIFFICULTY_LABELS[d]}
                  </option>
                ))}
              </select>
            </label>
            <label className="block md:col-span-2">
              <span className="mb-1.5 block text-xs font-medium text-slate-400">Механика</span>
              <select
                value={form.question_type}
                onChange={(e) => {
                  const nextType = e.target.value as FormState["question_type"];
                  // Для BUZZ финальная ставка недоступна — сбрасываем флаг.
                  setForm({ ...form, question_type: nextType, is_wager: nextType === "buzzer" ? false : form.is_wager });
                }}
                className="w-full rounded-xl border border-white/10 bg-slate-950/70 px-2 py-2.5 text-sm text-white outline-none"
              >
                {QUESTION_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {QUESTION_TYPE_LABELS[t]}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <label
            className={`flex items-start gap-3 rounded-2xl border p-3.5 ${
              isChoice ? "cursor-pointer border-amber-300/25 bg-amber-400/10" : "cursor-not-allowed border-white/10 bg-white/5 opacity-60"
            }`}
          >
            <input
              type="checkbox"
              checked={isChoice && form.is_wager}
              disabled={!isChoice}
              onChange={(e) => setForm({ ...form, is_wager: e.target.checked })}
              className="mt-0.5 h-4 w-4 accent-amber-400"
            />
            <span className="min-w-0">
              <span className="flex items-center gap-1.5 text-sm font-semibold text-amber-100">
                <Coins className="h-4 w-4" /> Ва-банк (финальная ставка)
              </span>
              <span className="mt-1 block text-xs leading-relaxed text-slate-400">
                {isChoice
                  ? "До показа вопроса игроки видят только тему и ставят часть своих очков. Верный ответ прибавит ставку к счёту, неверный — вычтет её."
                  : "Недоступно для механики BUZZ — выберите «Выбор ответа» или «На скорость»."}
              </span>
            </span>
          </label>

          {isChoice ? (
            <div className="space-y-2">
              <div className="text-xs font-medium text-slate-400">Варианты ответа (отметьте правильный)</div>
              {form.options.map((option, index) => (
                <div key={index} className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setForm({ ...form, correct_option_index: index })}
                    className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border font-display text-sm font-bold ${
                      form.correct_option_index === index
                        ? "border-emerald-300 bg-emerald-500 text-slate-950"
                        : "border-white/15 bg-white/5 text-slate-300"
                    }`}
                    title="Правильный вариант"
                  >
                    {String.fromCharCode(65 + index)}
                  </button>
                  <input
                    value={option}
                    onChange={(e) => setOption(index, e.target.value)}
                    required
                    placeholder={`Вариант ${String.fromCharCode(65 + index)}`}
                    className="min-w-0 flex-1 rounded-xl border border-white/10 bg-slate-950/60 px-3 py-2.5 text-sm text-white outline-none focus:border-blue-400/50"
                  />
                </div>
              ))}
            </div>
          ) : (
            <label className="block">
              <span className="mb-1.5 block text-xs font-medium text-slate-400">Правильный ответ (для ведущего)</span>
              <input
                value={form.correct_answer_text}
                onChange={(e) => setForm({ ...form, correct_answer_text: e.target.value })}
                required
                className="w-full rounded-xl border border-white/10 bg-slate-950/60 px-3 py-2.5 text-sm text-white outline-none focus:border-blue-400/50"
              />
            </label>
          )}

          <div className="grid gap-3 rounded-2xl border border-white/10 bg-white/5 p-4 md:grid-cols-[1fr_auto]">
            <div className="space-y-2">
              <div className="text-xs font-medium text-slate-400">Медиа (необязательно)</div>
              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={form.media_type}
                  onChange={(e) => setForm({ ...form, media_type: e.target.value as FormState["media_type"] })}
                  disabled={!form.media_url}
                  className="rounded-xl border border-white/10 bg-slate-950/70 px-2 py-2 text-xs text-white outline-none disabled:opacity-50"
                >
                  {MEDIA_TYPES.map((t) => (
                    <option key={t} value={t}>
                      {t === "none" ? "Без медиа" : t === "image" ? "Картинка" : "Аудио"}
                    </option>
                  ))}
                </select>
                <label className="cursor-pointer rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs font-semibold text-slate-200">
                  {uploading ? "Загружаем..." : "Загрузить файл"}
                  <input
                    type="file"
                    accept="image/png,image/jpeg,image/gif,image/webp,audio/mpeg,audio/ogg,audio/wav,audio/mp4"
                    className="hidden"
                    onChange={(e) => upload(e.target.files?.[0])}
                  />
                </label>
                {form.media_url && (
                  <button type="button" onClick={() => setForm({ ...form, media_url: "", media_type: "none" })} className="text-xs text-rose-300">
                    Убрать
                  </button>
                )}
              </div>
              <input
                value={form.media_url}
                onChange={(e) => setForm({ ...form, media_url: e.target.value })}
                placeholder="URL медиа или загрузите файл"
                className="w-full rounded-xl border border-white/10 bg-slate-950/60 px-3 py-2 text-xs text-white outline-none"
              />
            </div>
            {form.media_url && (
              <div className="flex items-center justify-center md:w-40">
                {form.media_type === "image" ? (
                  <img src={mediaUrl(form.media_url)} alt="" className="max-h-24 max-w-full rounded-xl object-contain" />
                ) : (
                  <audio controls preload="none" src={mediaUrl(form.media_url)} className="h-9 w-full" />
                )}
              </div>
            )}
          </div>

          {error && <div className="rounded-xl border border-rose-400/30 bg-rose-500/10 p-3 text-sm text-rose-100">{error}</div>}
          <div className="flex justify-end gap-2">
            <button type="button" onClick={onClose} className="rounded-xl border border-white/10 bg-white/5 px-4 py-2.5 text-sm font-semibold text-slate-300">
              Отмена
            </button>
            <button
              type="submit"
              disabled={saving || uploading}
              className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-500 to-fuchsia-500 px-5 py-2.5 text-sm font-bold text-white disabled:opacity-50"
            >
              {saving && <Loader2 className="h-4 w-4 animate-spin" />}
              {form.id ? "Сохранить изменения" : "Добавить вопрос"}
            </button>
          </div>
        </form>
      </GlassCard>
    </div>
  );
}
