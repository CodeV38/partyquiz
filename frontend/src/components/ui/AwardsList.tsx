import { motion } from "framer-motion";
import { Award } from "lucide-react";
import type { AwardEntry } from "../../types";
import { cn } from "../../lib/utils";

export function AwardsList({ awards, className }: { awards: AwardEntry[]; className?: string }) {
  if (!awards || awards.length === 0) return null;
  return (
    <div className={cn("space-y-2", className)}>
      <div className="flex items-center justify-center gap-2 text-[11px] font-semibold uppercase tracking-widest text-slate-400">
        <Award className="h-4 w-4 text-amber-300" /> Номинации вечера
      </div>
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        {awards.map((award, index) => (
          <motion.div
            key={award.key}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.15 + index * 0.07 }}
            className="flex items-start gap-2.5 rounded-2xl border border-white/10 bg-white/5 p-2.5"
          >
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-amber-400/15 text-lg">
              {award.emoji}
            </div>
            <div className="min-w-0 flex-1">
              <div className="text-[10px] font-semibold uppercase leading-tight tracking-wide text-amber-200/90">{award.title}</div>
              <div className="mt-0.5 truncate font-display text-sm font-bold text-white">
                {award.player_name}
                {award.team_name ? ` · ${award.team_name}` : ""}
              </div>
              <div className="mt-0.5 text-xs font-semibold leading-snug text-cyan-200">{award.value_label}</div>
              <div className="mt-0.5 text-[11px] leading-snug text-slate-400">{award.detail}</div>
            </div>
          </motion.div>
        ))}
      </div>
    </div>
  );
}
