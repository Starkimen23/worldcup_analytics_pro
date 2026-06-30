import { clsx } from "clsx";
import type { ButtonHTMLAttributes } from "react";

type ButtonVariant = "primary" | "secondary" | "ghost" | "gold";

export function Button({
  className,
  variant = "primary",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: ButtonVariant }) {
  const variants = {
    primary:
      "bg-gradient-to-r from-blue-600 to-cyan-500 text-white shadow-glow hover:from-blue-500 hover:to-cyan-400",
    secondary:
      "border border-line bg-white/5 text-slate-100 hover:border-cyan-300/50 hover:bg-white/10",
    ghost: "text-slate-300 hover:bg-white/10 hover:text-white",
    gold: "border border-gold/60 bg-gold/10 text-gold shadow-gold hover:bg-gold/15"
  };
  return (
    <button
      className={clsx(
        "inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition disabled:cursor-not-allowed disabled:opacity-50",
        variants[variant],
        className
      )}
      {...props}
    />
  );
}
