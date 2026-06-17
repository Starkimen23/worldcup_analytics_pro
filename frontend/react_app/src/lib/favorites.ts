"use client";

import { useCallback, useEffect, useState } from "react";

const FAVORITES_KEY = "draft_analytica_favorite_teams";
const FAVORITES_EVENT = "draft-analytica:favorites-changed";

export function useFavoriteTeams() {
  const [favorites, setFavorites] = useState<string[]>([]);

  useEffect(() => {
    const sync = () => setFavorites(readFavorites());
    sync();
    window.addEventListener("storage", sync);
    window.addEventListener(FAVORITES_EVENT, sync);
    return () => {
      window.removeEventListener("storage", sync);
      window.removeEventListener(FAVORITES_EVENT, sync);
    };
  }, []);

  const isFavorite = useCallback(
    (team: string) => favorites.some((favorite) => normalizeTeam(favorite) === normalizeTeam(team)),
    [favorites]
  );

  const toggleFavorite = useCallback((team: string) => {
    const current = readFavorites();
    const exists = current.some((favorite) => normalizeTeam(favorite) === normalizeTeam(team));
    const next = exists ? current.filter((favorite) => normalizeTeam(favorite) !== normalizeTeam(team)) : [...current, team];
    window.localStorage.setItem(FAVORITES_KEY, JSON.stringify(next));
    setFavorites(next);
    window.dispatchEvent(new Event(FAVORITES_EVENT));
  }, []);

  return { favorites, isFavorite, toggleFavorite };
}

function readFavorites() {
  try {
    const parsed = JSON.parse(window.localStorage.getItem(FAVORITES_KEY) || "[]");
    return Array.isArray(parsed) ? parsed.filter((value): value is string => typeof value === "string" && Boolean(value.trim())) : [];
  } catch {
    return [];
  }
}

function normalizeTeam(value: string) {
  return value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
}
