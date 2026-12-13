import type { HTMLAttributes } from "react";
import { cn } from "@/lib/utils";

interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: "neutral" | "accent" | "cyan" | "emerald" | "amber" | "rose";
}

export function Badge({
  className,
  tone = "neutral",
  ...props
}: BadgeProps) {
  const tones: Record<NonNullable<BadgeProps["tone"]>, string> = {
    neutral: "border-border bg-surface-elevated text-muted",
    accent: "border-accent/30 bg-accent/15 text-indigo-300",
    cyan: "border-accent-cyan/30 bg-accent-cyan/10 text-cyan-300",
    emerald: "border-accent-emerald/30 bg-accent-emerald/10 text-emerald-300",
    amber: "border-accent-amber/30 bg-accent-amber/10 text-amber-300",
    rose: "border-accent-rose/30 bg-accent-rose/10 text-rose-300",
  };

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-medium",
        tones[tone],
        className
      )}
      {...props}
    />
  );
}
