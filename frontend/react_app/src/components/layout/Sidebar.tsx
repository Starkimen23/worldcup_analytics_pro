"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import {
  BookOpen,
  CalendarCheck,
  CreditCard,
  Database,
  Download,
  History,
  Home,
  LayoutDashboard,
  ListOrdered,
  MessageSquare,
  Network,
  Shield,
  SlidersHorizontal,
  Swords,
  Sparkles,
  Target,
  Trophy,
  UserCircle,
  Users
} from "lucide-react";
import { clsx } from "clsx";
import { getStoredUser, type BetaUser } from "@/lib/auth";
import { COMPANY_NAME, PRODUCT_NAME } from "@/lib/brand";
import { NAV_ITEMS, NAV_SECTIONS } from "@/lib/constants";
import { Badge } from "@/components/ui/Badge";
import { useI18n } from "@/lib/i18n";

const iconMap = {
  LayoutDashboard,
  ListOrdered,
  Shield,
  Swords,
  Trophy,
  Network,
  Database,
  Users,
  History,
  Target,
  SlidersHorizontal,
  Download,
  BookOpen,
  CalendarCheck,
  Home,
  MessageSquare,
  CreditCard,
  UserCircle
};

export function Sidebar() {
  const pathname = usePathname();
  const [user, setUser] = useState<BetaUser | null>(null);
  const { t } = useI18n();

  useEffect(() => {
    setUser(getStoredUser());
  }, []);

  const hasFullAccess = user?.plan === "premium" || user?.plan === "pro" || user?.plan === "pro_world_cup_pass" || user?.plan === "admin";

  return (
    <aside className="fixed inset-y-0 left-0 z-40 hidden h-[100dvh] w-72 flex-col border-r border-line bg-command-900/90 p-5 shadow-glass backdrop-blur-2xl lg:flex">
      <Link href="/dashboard" className="mb-5 flex shrink-0 items-center gap-3 rounded-lg border border-line bg-command-850/90 p-3 shadow-sm">
        <div className="grid h-11 w-11 place-items-center rounded-lg border border-cyan-400/25 bg-cyan-500 font-black text-command-950 shadow-glow">
          26
        </div>
        <div>
          <p className="text-sm font-black uppercase text-[rgb(var(--ink))]">{PRODUCT_NAME}</p>
          <p className="text-xs text-[rgb(var(--muted))]">by {COMPANY_NAME}</p>
        </div>
      </Link>

      <div className="mb-4 flex shrink-0 items-center justify-between">
        <Badge variant="gold">Especial 2026</Badge>
        <Badge variant={hasFullAccess ? "gold" : "blue"}>{hasFullAccess ? t("common.activeAccess") : t("common.worldCupPass")}</Badge>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto pr-1 pb-4">
        <nav className="space-y-5">
          {Object.entries(NAV_SECTIONS).map(([section, title]) => (
            <section key={section}>
              <p className="mb-2 px-2 text-[11px] font-bold uppercase text-[rgb(var(--muted))]">{t(`nav.sections.${section}`, title)}</p>
              <div className="space-y-1">
                {NAV_ITEMS.filter((item) => item.section === section).map((item) => {
                  const Icon = iconMap[item.icon as keyof typeof iconMap];
                  const active = pathname === item.href || pathname.startsWith(item.href);
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={clsx(
                        "flex min-h-10 items-center gap-3 rounded-xl px-3 py-2 text-sm font-semibold transition",
                        active
                          ? "bg-cyan-500 text-command-950 shadow-glow"
                          : "text-[rgb(var(--muted))] hover:bg-command-850 hover:text-[rgb(var(--ink))]"
                      )}
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      <span className="leading-5">{t(item.labelKey, item.label)}</span>
                    </Link>
                  );
                })}
              </div>
            </section>
          ))}
        </nav>
      </div>

      <div className="mt-4 shrink-0 rounded-lg border border-line bg-command-900/90 p-4 shadow-sm">
        <p className="text-xs font-bold uppercase text-[rgb(var(--muted))]">World Cup Pass</p>
        <p className="mt-2 flex items-center gap-2 font-semibold text-[rgb(var(--ink))]">
          <Sparkles className="h-4 w-4 text-gold" />
          {COMPANY_NAME} / Mundial 2026
        </p>
        <p className="mt-1 text-xs text-[rgb(var(--muted))]">
          {hasFullAccess ? "Acceso completo activo." : "Explora gratis o desbloquea el World Cup Pass."}
        </p>
      </div>
    </aside>
  );
}
