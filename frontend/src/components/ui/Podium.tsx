import { motion } from "framer-motion";
import { Crown } from "lucide-react";
import type { LeaderboardEntry } from "../../types";
import { cn, formatScore } from "../../lib/utils";

export function Podium({ entries, className }: { entries: LeaderboardEntry[]; className?: string }) {
  const first = entries[0];
  const second = entries[1];
  const third = entries[2];
  if (!first) {
    return <div className={cn("text-center text-slate-400", className)}>Пока нет результатов</div>;
  }
  const places = [
    { entry: second, place: 2, height: "h-40 md:h-64", color: "from-slate-300/25 to-slate-500/10", medal: "🥈" },
    { entry: first, place: 1, height: "h-56 md:h-80", color: "from-yellow-300/30 to-amber-500/10", medal: "🥇" },
    { entry: third, place: 3, height: "h-32 md:h-48", color: "from-orange-400/25 to-amber-700/10", medal: "🥉" },
  ];
  return (
    <div className={cn("flex items-end justify-center gap-3 md:gap-6", className)}>
      {places.map(({ entry, place, height, color, medal }) => (
        <div key={place} className="flex w-28 flex-col items-center md:w-52 lg:w-60">
          {entry ? (
            <motion.div
              initial={{ opacity: 0, y: 24 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: place === 1 ? 0.25 : 0.1, type: "spring", stiffness: 240, damping: 22 }}
              className="mb-3 flex flex-col items-center text-center"
            >
              <div className="mb-1 text-3xl md:text-5xl">{medal}</div>
              {place === 1 && <Crown className="mb-1 h-6 w-6 text-yellow-300 md:h-8 md:w-8" />}
              <div className="max-w-full truncate font-display text-base font-bold text-white md:text-2xl">{entry.name}</div>
              <div className={cn("mt-1 font-display font-bold tabular-nums", place === 1 ? "text-xl text-yellow-200 md:text-3xl" : "text-sm text-slate-200 md:text-xl")}>
                {formatScore(entry.score)}
              </div>
            </motion.div>
          ) : (
            <div className="mb-3 h-[92px]" />
          )}
          <motion.div
            initial={{ height: 0 }}
            animate={{ height: "auto" }}
            transition={{ delay: 0.1 + (3 - place) * 0.08, duration: 0.45 }}
            className={cn("flex w-full items-start justify-center rounded-t-2xl border border-white/10 bg-gradient-to-b pt-4 font-display text-3xl font-extrabold text-white/80 md:pt-5 md:text-6xl", height, color)}
          >
            {place}
          </motion.div>
        </div>
      ))}
    </div>
  );
}
