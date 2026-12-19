import { useState } from "react";
import { createPortal } from "react-dom";
import { Cast, Copy, ExternalLink, Monitor, Wifi, X } from "lucide-react";
import { api } from "../api";
import { GlassCard } from "./ui/GlassCard";

type PresentationWindow = Window & {
  PresentationRequest?: new (url: string) => { start(): Promise<unknown> };
};

function networkOrigin(value: string): string {
  try {
    const url = new URL(value);
    if (!["http:", "https:"].includes(url.protocol)) return "";
    if (["localhost", "127.0.0.1", "[::1]", "0.0.0.0"].includes(url.hostname)) return "";
    return url.origin;
  } catch {
    return "";
  }
}

export function TvScreenButton({ code, className }: { code: string; className: string }) {
  const [open, setOpen] = useState(false);
  const [origin, setOrigin] = useState(() => networkOrigin(window.location.origin));
  const [copyStatus, setCopyStatus] = useState("");
  const [castStatus, setCastStatus] = useState("");
  const [casting, setCasting] = useState(false);
  const Presentation = (window as PresentationWindow).PresentationRequest;
  const screenPath = `/screen/${encodeURIComponent(code)}`;
  const tvUrl = origin ? origin + screenPath : "";

  const show = () => {
    setOpen(true);
    setCopyStatus("");
    setCastStatus("");
    const current = networkOrigin(window.location.origin);
    if (current) {
      setOrigin(current);
    } else {
      api.getConfig().then(config => setOrigin(networkOrigin(config.frontend_base_url))).catch(() => undefined);
    }
  };

  const copy = async () => {
    try {
      if (!navigator.clipboard) throw new Error();
      await navigator.clipboard.writeText(tvUrl);
      setCopyStatus("Ссылка скопирована");
    } catch {
      setCopyStatus("Выделите ссылку и скопируйте вручную");
    }
  };

  const chooseDisplay = async () => {
    if (!Presentation || !tvUrl) return;
    setCasting(true);
    setCastStatus("");
    try {
      await new Presentation(tvUrl).start();
      setCastStatus("Экран подключён");
    } catch {
      setCastStatus("Не удалось подключиться. Попробуйте трансляцию вкладки или браузер ТВ.");
    } finally {
      setCasting(false);
    }
  };

  return <>
    <button type="button" className={className} onClick={show}>
      <Monitor className="h-4 w-4 shrink-0" /> Экран
    </button>
    {open && createPortal(
      <div role="dialog" aria-modal="true" aria-label="Подключение телевизора"
        onKeyDown={event => { if (event.key === "Escape") setOpen(false); }}
        className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-slate-950/95 p-3 sm:p-6">
        <GlassCard className="my-auto w-full max-w-lg p-4 sm:p-6">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h2 className="font-display text-xl font-bold text-white">Куда вывести игру?</h2>
              <p className="mt-1 text-sm text-slate-300">Комната {code} · общий экран без ответов ведущего.</p>
            </div>
            <button type="button" autoFocus aria-label="Закрыть" onClick={() => setOpen(false)}
              className="rounded-xl border border-white/10 p-2 text-slate-200"><X className="h-5 w-5" /></button>
          </div>

          <a href={screenPath} target="_blank" rel="noreferrer"
            className="mt-4 flex min-h-14 items-center justify-between gap-3 rounded-2xl bg-gradient-to-r from-blue-500 to-fuchsia-500 px-4 font-semibold text-white">
            <span className="flex items-center gap-2"><Monitor className="h-5 w-5" /> На этом компьютере</span>
            <ExternalLink className="h-4 w-4" />
          </a>

          <section className="mt-3 rounded-2xl border border-cyan-400/25 bg-cyan-400/5 p-3">
            <h3 className="flex items-center gap-2 font-semibold text-cyan-100"><Wifi className="h-5 w-5" /> Smart TV по Wi-Fi</h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-300">Подключите телевизор и компьютер к одной сети. В браузере ТВ откройте ссылку.</p>
            {tvUrl ? (
              <>
                <textarea aria-label="Адрес игрового экрана" value={tvUrl} rows={2} readOnly onFocus={e => e.target.select()}
                  className="mt-2 w-full min-w-0 resize-none rounded-xl border border-white/15 bg-slate-950/70 px-3 py-2 text-sm text-white [overflow-wrap:anywhere]" />
                <button type="button" onClick={copy} className="mt-2 flex min-h-11 w-full items-center justify-center gap-2 rounded-xl border border-cyan-300/25 bg-cyan-400/10 px-3 text-sm font-bold text-cyan-100">
                  <Copy className="h-4 w-4" /> Копировать адрес
                </button>
                {copyStatus && <p role="status" className="mt-2 text-xs text-cyan-100">{copyStatus}</p>}
              </>
            ) : <p className="mt-2 text-sm text-amber-200">Откройте пульт по IP компьютера в Wi-Fi. Windows: запустите start.bat.</p>}
          </section>

          <section className="mt-3 rounded-2xl border border-white/10 bg-white/5 p-3">
            <h3 className="flex items-center gap-2 font-semibold text-white"><Cast className="h-5 w-5" /> Беспроводной дисплей</h3>
            {Presentation && tvUrl && (
              <button type="button" disabled={casting} onClick={chooseDisplay}
                className="mt-2 min-h-12 w-full rounded-xl bg-blue-600 px-3 font-semibold text-white disabled:opacity-50">
                {casting ? "Подключаем…" : "Выбрать телевизор"}
              </button>
            )}
            {castStatus && <p role="status" className="mt-2 text-sm text-amber-100">{castStatus}</p>}
            <p className="mt-2 text-sm leading-relaxed text-slate-300">
              <b className="text-white">Chromecast / Google TV:</b> откройте экран на компьютере, в Chrome выберите трансляцию вкладки и телевизор.
            </p>
            <p className="mt-2 text-sm leading-relaxed text-slate-300">
              <b className="text-white">Miracast (Windows):</b> нажмите Win + K, выберите ТВ, затем перенесите окно игры на него в режиме «Расширить».
            </p>
            <a href={screenPath} target="_blank" rel="noreferrer"
              className="mt-3 flex min-h-11 items-center justify-center gap-2 rounded-xl border border-white/15 bg-white/10 px-3 text-center text-sm font-semibold text-white">
              <Cast className="h-4 w-4" /> Открыть экран для трансляции
            </a>
          </section>
        </GlassCard>
      </div>,
      document.body
    )}
  </>;
}
