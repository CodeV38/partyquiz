import { motion } from "framer-motion";
import { Crown } from "lucide-react";
import type { LeaderboardEntry } from "../../types";
import { cn, formatScore } from "../../lib/utils";

const MEDALS = ["🥇", "🥈", "🥉"];

export function Leaderboard({
  entries,
  compact = false,
  limit,
  className,
}: {
  entries: LeaderboardEntry[];
  compact?: boolean;
  limit?: number;
  className?: string;
}) {
  const visible = typeof limit === "number" ? entries.slice(0, limit) : entries;
  if (!visible.length) {
    return <div className="rounded-2xl border border-dashed border-white/15 p-6 text-center text-slate-400">Пока никто не набрал очки</div>;
  }
  return (
    <div className={cn("flex flex-col gap-2", className)}>
      {visible.map((entry) => (
        <motion.div
          layout
          key={entry.id}
          transition={{ type: "spring", stiffness: 380, damping: 32 }}
          className={cn(
            "flex items-center gap-3 rounded-2xl border px-4",
            compact ? "py-2.5" : "py-3.5",
            entry.is_current
              ? "border-cyan-300/50 bg-cyan-400/10"
              : entry.rank === 1
                ? "border-yellow-300/35 bg-yellow-300/10"
                : "border-white/10 bg-white/5",
          )}
        >
          <div className="flex w-9 shrink-0 items-center justify-center font-display text-base font-bold text-slate-300">
            {entry.rank <= 3 ? MEDALS[entry.rank - 1] : entry.rank}
          </div>
          {entry.color && (
            <span className="h-3 w-3 shrink-0 rounded-full" style={{ backgroundColor: entry.color }} />
          )}
          <div className="min-w-0 flex-1 truncate text-base font-semibold text-white">
            {entry.name}
            {entry.is_current && <span className="ml-2 text-xs font-medium text-cyan-200">это ты</span>}
          </div>
          {entry.rank === 1 && <Crown className="h-5 w-5 shrink-0 text-yellow-300" />}
          <div className="shrink-0 font-display text-base font-bold tabular-nums text-white md:text-lg">
            {formatScore(entry.score)}
          </div>
        </motion.div>
      ))}
    </div>
  );
}
