import { motion } from "framer-motion";
import { Zap } from "lucide-react";
import { cn } from "../../lib/utils";

interface BuzzButtonProps {
  disabled?: boolean;
  onPress?: () => void;
  label?: string;
  className?: string;
}

export function BuzzButton({ disabled = false, onPress, label = "BUZZ", className }: BuzzButtonProps) {
  return (
    <motion.button
      type="button"
      disabled={disabled}
      onClick={onPress}
      whileTap={disabled ? undefined : { scale: 0.93 }}
      animate={disabled ? { scale: 1 } : { scale: [1, 1.03, 1] }}
      transition={disabled ? { duration: 0.15 } : { duration: 1.8, repeat: Infinity, ease: "easeInOut" }}
      className={cn(
        "relative flex h-60 w-60 max-h-[58vw] max-w-[58vw] items-center justify-center rounded-full border-4 border-white/25 bg-gradient-to-br from-rose-500 via-pink-500 to-fuchsia-600 font-display text-4xl font-extrabold tracking-wider text-white transition",
        !disabled && "buzz-glow cursor-pointer active:brightness-110",
        disabled && "cursor-not-allowed opacity-40 saturate-50",
        className,
      )}
      aria-label="Нажать кнопку BUZZ"
    >
      <span className="pointer-events-none absolute inset-2 rounded-full border border-white/20" />
      <span className="pointer-events-none absolute inset-0 rounded-full bg-[radial-gradient(circle_at_30%_25%,rgba(255,255,255,0.35),transparent_45%)]" />
      <Zap className="mr-1 h-8 w-8" fill="currentColor" />
      {disabled ? "ЖДИ" : label}
    </motion.button>
  );
}
