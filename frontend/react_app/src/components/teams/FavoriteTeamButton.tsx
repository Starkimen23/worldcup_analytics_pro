"use client";

import { Star } from "lucide-react";
import { clsx } from "clsx";

export function FavoriteTeamButton({
  team,
  active,
  onToggle,
  compact = false
}: {
  team: string;
  active: boolean;
  onToggle: () => void;
  compact?: boolean;
}) {
  const label = active ? `Quitar ${team} de favoritos` : `Añadir ${team} a favoritos`;
  return (
    <button
      type="button"
      className={clsx(
        "inline-flex shrink-0 items-center justify-center rounded-lg border transition focus-visible:outline focus-visible:outline-2",
        compact ? "h-9 w-9" : "h-10 gap-2 px-3 text-sm font-semibold",
        active ? "border-gold/60 bg-gold/15 text-gold" : "border-line bg-command-950/70 text-slate-300 hover:border-gold/45 hover:text-gold"
      )}
      onClick={onToggle}
      aria-pressed={active}
      aria-label={label}
      title={label}
    >
      <Star className="h-4 w-4" fill={active ? "currentColor" : "none"} />
      {!compact ? (active ? "Favorita" : "Favorito") : null}
    </button>
  );
}
