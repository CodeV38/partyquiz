import { QRCodeSVG } from "qrcode.react";
import { cn } from "../../lib/utils";

interface QrCardProps {
  value: string;
  label: string;
  hint?: string;
  size?: number;
  className?: string;
}

export function QrCard({ value, label, hint, size = 190, className }: QrCardProps) {
  return (
    <div className={cn("flex flex-col items-center rounded-3xl bg-white p-4 text-center shadow-2xl", className)}>
      <div className="rounded-xl bg-white p-1">
        <QRCodeSVG value={value} size={size} level="M" bgColor="#FFFFFF" fgColor="#0B0F19" marginSize={1} />
      </div>
      <div className="mt-3 font-display text-base font-bold text-slate-900">{label}</div>
      {hint && <div className="mt-1 max-w-[230px] text-xs font-medium leading-snug text-slate-500">{hint}</div>}
    </div>
  );
}
