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
      "bg-cyan-500 text-command-950 shadow-glow hover:bg-cyan-400",
    secondary:
      "border border-line bg-command-900/80 text-[rgb(var(--ink))] shadow-sm hover:border-cyan-400/30 hover:bg-command-850",
    ghost: "text-[rgb(var(--muted))] hover:bg-command-900 hover:text-[rgb(var(--ink))]",
    gold: "border border-gold/50 bg-gold/10 text-gold shadow-gold hover:bg-gold/20"
  };
  return (
    <button
      className={clsx(
        "inline-flex min-h-10 items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition duration-200 hover:-translate-y-0.5 focus-visible:outline-blue-600 disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:translate-y-0",
        variants[variant],
        className
      )}
      {...props}
    />
  );
}
