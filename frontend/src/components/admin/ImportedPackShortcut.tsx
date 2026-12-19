import { useEffect, useState } from "react";
import { api } from "../../api";

export const IMPORTED_PACK_SEARCH = "Актуально-аморальный ·";

export function ImportedPackShortcut({ onClick }: { onClick: () => void }) {
  const [total, setTotal] = useState(0);
  useEffect(() => {
    api.listBank({ search: IMPORTED_PACK_SEARCH, limit: 1 }).then(data => setTotal(data.total)).catch(() => undefined);
  }, []);
  if (!total) return null;
  return <button type="button" onClick={onClick}
    className="rounded-xl border border-cyan-400/30 bg-cyan-400/10 px-4 py-2 text-sm font-semibold text-cyan-100">
    Пак «Актуально-аморальный» · {total} вопросов
  </button>;
}
