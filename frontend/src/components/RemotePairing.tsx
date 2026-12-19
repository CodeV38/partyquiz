import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Smartphone } from "lucide-react";
import { api } from "../api";
import { QrCard } from "./ui/QrCard";

const loopback = (url: URL) => ["localhost", "127.0.0.1", "[::1]", "0.0.0.0"].includes(url.hostname);

export function RemotePairing({ code, token }: { code: string; token: string }) {
  const [link, setLink] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!link) return;
    const timeout = window.setTimeout(() => setLink(""), 120000);
    return () => window.clearTimeout(timeout);
  }, [link]);

  const open = async () => {
    setBusy(true);
    setError("");
    try {
      let base = new URL(window.location.origin);
      if (loopback(base)) {
        const config = await api.getConfig();
        base = new URL(config.frontend_base_url);
        if (loopback(base) || !["https:", "http:"].includes(base.protocol)) {
          setError("Откройте пульт по Wi-Fi адресу компьютера вместо localhost. В Windows можно запустить start.bat.");
          return;
        }
      }
      const { ticket } = await api.issueRemote(code, token);
      setLink(`${base.origin}/host/${code}#pair=${ticket}`);
    } catch {
      setError("Не удалось создать QR-код. Проверьте подключение и адрес игры.");
    } finally {
      setBusy(false);
    }
  };

  return <>
    <button type="button" disabled={busy} onClick={open}
      className="mb-3 flex min-h-12 items-center justify-center gap-2 rounded-2xl border border-cyan-300/25 bg-cyan-400/10 text-sm font-semibold text-cyan-100">
      <Smartphone className="h-4 w-4" /> Подключить пульт к телефону
    </button>
    {error && <p role="alert" className="mb-3 text-sm text-amber-200">{error}</p>}
    {link && createPortal(<div role="dialog" aria-modal="true" aria-label="Подключение телефона"
      className="fixed inset-0 z-50 flex flex-col items-center justify-center gap-4 bg-slate-950/95 p-5 text-center">
      <h2 className="font-display text-xl font-bold">Пульт на телефоне</h2>
      <p className="max-w-xs text-sm text-slate-300">Откройте камеру телефона в той же сети Wi-Fi. Код даёт управление игрой. Показывайте его только ведущему.</p>
      <QrCard value={link} label="Только для ведущего" hint="Один вход в течение 2 минут" size={216} />
      <button type="button" autoFocus onClick={() => setLink("")}
        className="min-h-14 w-full max-w-xs rounded-2xl bg-blue-600 font-bold">Скрыть код</button>
    </div>, document.body)}
  </>;
}
