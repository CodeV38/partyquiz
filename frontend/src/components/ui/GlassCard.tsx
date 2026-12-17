import { motion, type HTMLMotionProps } from "framer-motion";
import { cn } from "../../lib/utils";

interface GlassCardProps extends HTMLMotionProps<"div"> {
  className?: string;
  glow?: boolean;
}

export function GlassCard({ className, glow = false, children, ...rest }: GlassCardProps) {
  return (
    <motion.div
      className={cn("glass rounded-3xl", glow && "aurora-ring", className)}
      {...rest}
    >
      {children}
    </motion.div>
  );
}
