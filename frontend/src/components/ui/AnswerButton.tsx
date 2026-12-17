import { Circle, Diamond, Square, Triangle, Check, X } from "lucide-react";
import { motion } from "framer-motion";
import { cn } from "../../lib/utils";

export const ANSWER_META = [
  { color: "#EF4444", letter: "A", Icon: Triangle },
  { color: "#3B82F6", letter: "B", Icon: Diamond },
  { color: "#F59E0B", letter: "C", Icon: Circle },
  { color: "#10B981", letter: "D", Icon: Square },
] as const;

interface AnswerButtonProps {
  index: number;
  text: string;
  selected?: boolean;
  correct?: boolean;
  wrong?: boolean;
  revealed?: boolean;
  disabled?: boolean;
  compact?: boolean;
  onClick?: () => void;
  className?: string;
}

export function AnswerButton({
  index,
  text,
  selected = false,
  correct = false,
  wrong = false,
  revealed = false,
  disabled = false,
  compact = false,
  onClick,
  className,
}: AnswerButtonProps) {
  const meta = ANSWER_META[index % 4];
  const Icon = meta.Icon;
  const isDimmed = revealed && !correct && !selected;
  const stateRing = correct
    ? "ring-4 ring-white shadow-[0_0_45px_rgba(255,255,255,0.35)]"
    : wrong
      ? "ring-2 ring-rose-300/70 opacity-70"
      : selected
        ? "ring-4 ring-white/90"
        : "ring-1 ring-white/15";

  return (
    <motion.button
      type="button"
      layout
      whileTap={onClick && !disabled ? { scale: 0.975 } : undefined}
      onClick={onClick}
      disabled={disabled || !onClick}
      aria-pressed={selected}
      className={cn(
        "group relative flex w-full items-center gap-3 overflow-hidden rounded-2xl border border-white/15 px-4 text-left font-semibold text-white transition-all",
        compact ? "min-h-[56px] py-3 text-base" : "min-h-[72px] py-4 text-xl md:text-2xl",
        onClick && !disabled ? "cursor-pointer hover:brightness-110" : "cursor-default",
        isDimmed && "opacity-45 saturate-50",
        stateRing,
        className,
      )}
      style={{
        background: `linear-gradient(135deg, ${meta.color}f2 0%, ${meta.color}c4 58%, ${meta.color}9e 100%)`,
        boxShadow: correct ? `0 0 44px ${meta.color}88` : undefined,
      }}
    >
      <span
        className={cn(
          "flex shrink-0 items-center justify-center rounded-xl bg-black/20 font-display font-bold text-white/95",
          compact ? "h-10 w-10 text-sm" : "h-12 w-12 text-base md:h-14 md:w-14 md:text-lg",
        )}
      >
        <Icon className={compact ? "h-5 w-5" : "h-6 w-6 md:h-7 md:w-7"} strokeWidth={2.6} />
      </span>
      <span className="min-w-0 flex-1 leading-snug [overflow-wrap:anywhere]">{text}</span>
      <span className="hidden shrink-0 font-display text-sm font-bold text-white/60 sm:block">
        {meta.letter}
      </span>
      {correct && (
        <span className="absolute right-3 top-3 flex h-7 w-7 items-center justify-center rounded-full bg-white text-emerald-600 shadow-lg">
          <Check className="h-5 w-5" strokeWidth={3} />
        </span>
      )}
      {wrong && (
        <span className="absolute right-3 top-3 flex h-7 w-7 items-center justify-center rounded-full bg-rose-950/80 text-rose-100">
          <X className="h-4 w-4" strokeWidth={3} />
        </span>
      )}
    </motion.button>
  );
}
