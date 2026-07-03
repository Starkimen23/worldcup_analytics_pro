"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { LogOut, Sparkles } from "lucide-react";
import { clearSession, getStoredUser, type BetaUser } from "@/lib/auth";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { MobileNavDrawer } from "@/components/layout/MobileNavDrawer";
import { COMPANY_NAME, PRODUCT_NAME } from "@/lib/brand";
import { LanguageToggle } from "@/components/layout/LanguageToggle";
import { AccessibilityControls } from "@/components/layout/AccessibilityControls";
import { useI18n } from "@/lib/i18n";

export function Topbar() {
  const [user, setUser] = useState<BetaUser | null>(null);
  const { t } = useI18n();

  useEffect(() => {
    setUser(getStoredUser());
  }, []);

  function logout() {
    clearSession();
    window.location.href = "/";
  }

  const hasFullAccess = user?.plan === "premium" || user?.plan === "pro" || user?.plan === "pro_world_cup_pass" || user?.plan === "admin";

  return (
    <header className="sticky top-0 z-30 border-b border-line bg-command-850/90 px-4 py-3 shadow-sm backdrop-blur-2xl lg:px-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <MobileNavDrawer />
          <div>
            <p className="text-xs font-bold uppercase text-blue-700">by {COMPANY_NAME}</p>
            <h1 className="text-lg font-black text-[rgb(var(--ink))]">{PRODUCT_NAME}</h1>
          </div>
        </div>
        <div className="flex min-w-0 flex-wrap items-center justify-end gap-3">
          <AccessibilityControls compact />
          <LanguageToggle compact />
          <Badge variant={hasFullAccess ? "gold" : "blue"}>
            <Sparkles className="h-3 w-3" />
            {hasFullAccess ? t("common.fullAccessActive") : t("common.worldCupPass")}
          </Badge>
          {!hasFullAccess ? (
            <Link
              href="/pricing"
              className="hidden rounded-lg border border-gold/50 bg-gold/10 px-4 py-2 text-sm font-bold text-slate-950 transition hover:bg-gold/20 md:inline-flex"
            >
              World Cup Pass
            </Link>
          ) : null}
          {user ? (
            <div className="hidden max-w-56 truncate rounded-lg border border-line bg-command-900 px-3 py-2 text-sm text-[rgb(var(--ink))] md:block">
              {user.display_name || user.username}
            </div>
          ) : null}
          {user ? (
            <Button variant="secondary" className="hidden md:inline-flex" onClick={logout}>
              <LogOut className="h-4 w-4" />
              {t("common.signOut")}
            </Button>
          ) : null}
        </div>
      </div>
    </header>
  );
}
