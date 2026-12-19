import { motion } from "framer-motion";
import { Crown } from "lucide-react";
import type { LeaderboardEntry } from "../../types";
import { cn, formatScore } from "../../lib/utils";

export function Podium({
  entries,
  className,
  compact = false,
}: {
  entries: LeaderboardEntry[];
  className?: string;
  compact?: boolean;
}) {
  const first = entries[0];
  const second = entries[1];
  const third = entries[2];
  if (!first) {
    return <div className={cn("text-center text-slate-400", className)}>Пока нет результатов</div>;
  }
  const places = [
    {
      entry: second,
      place: 2,
      height: compact ? "h-24" : "h-40 md:h-64",
      color: "from-slate-300/25 to-slate-500/10",
      medal: "🥈",
    },
    {
      entry: first,
      place: 1,
      height: compact ? "h-32" : "h-56 md:h-80",
      color: "from-yellow-300/30 to-amber-500/10",
      medal: "🥇",
    },
    {
      entry: third,
      place: 3,
      height: compact ? "h-20" : "h-32 md:h-48",
      color: "from-orange-400/25 to-amber-700/10",
      medal: "🥉",
    },
  ];
  return (
    <div className={cn("flex items-end justify-center", compact ? "gap-2" : "gap-3 md:gap-6", className)}>
      {places.map(({ entry, place, height, color, medal }) => (
        <div key={place} className={cn("flex flex-col items-center", compact ? "w-24 md:w-28" : "w-28 md:w-52 lg:w-60")}>
          {entry ? (
            <motion.div
              initial={{ opacity: 0, y: 24 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: place === 1 ? 0.25 : 0.1, type: "spring", stiffness: 240, damping: 22 }}
              className={cn("flex w-full flex-col items-center text-center", compact ? "mb-2" : "mb-3")}
            >
              <div className={cn("mb-1", compact ? "text-2xl" : "text-3xl md:text-5xl")}>{medal}</div>
              {place === 1 && (
                <Crown className={cn("mb-1 text-yellow-300", compact ? "h-5 w-5" : "h-6 w-6 md:h-8 md:w-8")} />
              )}
              <div
                className={cn(
                  "max-w-full truncate font-display font-bold text-white",
                  compact ? "text-sm" : "text-base md:text-2xl",
                )}
              >
                {entry.name}
              </div>
              <div
                className={cn(
                  "font-display font-bold tabular-nums",
                  compact ? "mt-0.5" : "mt-1",
                  compact
                    ? place === 1
                      ? "text-lg text-yellow-200"
                      : "text-sm text-slate-200"
                    : place === 1
                      ? "text-xl text-yellow-200 md:text-3xl"
                      : "text-sm text-slate-200 md:text-xl",
                )}
              >
                {formatScore(entry.score)}
              </div>
            </motion.div>
          ) : (
            <div className={cn(compact ? "mb-2 h-[64px]" : "mb-3 h-[92px]")} />
          )}
          <motion.div
            initial={{ opacity: 0, scaleY: 0 }}
            animate={{ opacity: 1, scaleY: 1 }}
            transition={{ delay: 0.1 + (3 - place) * 0.08, duration: 0.45 }}
            className={cn(
              "flex w-full origin-bottom items-start justify-center rounded-t-2xl border border-white/10 bg-gradient-to-b font-display font-extrabold text-white/80",
              compact ? "pt-2.5 text-2xl" : "pt-4 text-3xl md:pt-5 md:text-6xl",
              height,
              color,
            )}
          >
            {place}
          </motion.div>
        </div>
      ))}
    </div>
  );
}
