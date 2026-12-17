import type { ReactNode } from "react";
import { cn } from "../../lib/utils";

type Tone = "blue" | "violet" | "green" | "amber" | "red" | "slate" | "gold";

const TONES: Record<Tone, string> = {
  blue: "bg-blue-500/15 text-blue-200 border-blue-400/30",
  violet: "bg-violet-500/15 text-violet-200 border-violet-400/30",
  green: "bg-emerald-500/15 text-emerald-200 border-emerald-400/30",
  amber: "bg-amber-500/15 text-amber-200 border-amber-400/30",
  red: "bg-rose-500/15 text-rose-200 border-rose-400/30",
  slate: "bg-slate-500/15 text-slate-200 border-slate-400/25",
  gold: "bg-yellow-400/15 text-yellow-100 border-yellow-300/35",
};

export function Badge({
  children,
  tone = "slate",
  className,
}: {
  children: ReactNode;
  tone?: Tone;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wide",
        TONES[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}
