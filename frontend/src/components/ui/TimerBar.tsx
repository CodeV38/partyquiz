import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { Clock3 } from "lucide-react";
import { cn, formatSeconds } from "../../lib/utils";

interface TimerBarProps {
  timerKey: string;
  remainingMs: number;
  totalMs: number;
  frozen?: boolean;
  compact?: boolean;
  showNumber?: boolean;
  onTick?: () => void;
  className?: string;
}

export function TimerBar({
  timerKey,
  remainingMs,
  totalMs,
  frozen = false,
  compact = false,
  showNumber = true,
  onTick,
  className,
}: TimerBarProps) {
  const [left, setLeft] = useState(remainingMs);
  const onTickRef = useRef(onTick);
  onTickRef.current = onTick;
  const lastSecondRef = useRef<number | null>(null);

  useEffect(() => {
    setLeft(remainingMs);
    lastSecondRef.current = Math.ceil(remainingMs / 1000);
    if (frozen || remainingMs <= 0) return;
    const endAt = Date.now() + remainingMs;
    const update = () => {
      const next = Math.max(0, endAt - Date.now());
      setLeft(next);
      const sec = Math.ceil(next / 1000);
      if (sec !== lastSecondRef.current) {
        if (lastSecondRef.current !== null && sec <= 5 && sec > 0) onTickRef.current?.();
        lastSecondRef.current = sec;
      }
    };
    const timer = window.setInterval(update, 100);
    return () => window.clearInterval(timer);
    // remainingMs меняется при каждом room_state — пересоздаём таймер от актуального остатка.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [timerKey, remainingMs, frozen]);

  const safeTotal = Math.max(1, totalMs);
  const ratio = Math.max(0, Math.min(1, left / safeTotal));
  const urgent = left > 0 && left <= 5000;
  const warning = ratio <= 0.45 && !urgent;
  const barColor = urgent ? "#F43F5E" : warning ? "#F59E0B" : "#10B981";
  const textColor = urgent ? "text-rose-300" : warning ? "text-amber-300" : "text-emerald-300";

  return (
    <div className={cn("flex items-center gap-3", className)}>
      {showNumber && (
        <div className={cn("flex items-center gap-2 font-display font-bold tabular-nums", compact ? "text-xl" : "text-3xl md:text-4xl", textColor)}>
          <Clock3 className={compact ? "h-5 w-5" : "h-7 w-7"} />
          {formatSeconds(left)}
        </div>
      )}
      <div className={cn("relative flex-1 overflow-hidden rounded-full bg-white/10", compact ? "h-2.5" : "h-4")}>
        <motion.div
          className="absolute inset-y-0 left-0 rounded-full"
          style={{ backgroundColor: barColor, boxShadow: `0 0 20px ${barColor}88` }}
          animate={{ width: `${ratio * 100}%` }}
          transition={{ ease: "linear", duration: 0.12 }}
        />
      </div>
    </div>
  );
}
