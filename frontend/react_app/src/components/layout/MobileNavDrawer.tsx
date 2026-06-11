"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ComponentType } from "react";
import { useEffect, useState } from "react";
import {
  BarChart3,
  BookOpen,
  CalendarCheck,
  CreditCard,
  Database,
  Download,
  History,
  Home,
  ListOrdered,
  LogOut,
  Menu,
  MessageSquare,
  Network,
  Shield,
  SlidersHorizontal,
  Swords,
  Target,
  Trophy,
  UserCircle,
  Users,
  X
} from "lucide-react";
import { clsx } from "clsx";
import { clearSession, getStoredUser, type BetaUser } from "@/lib/auth";
import { COMPANY_NAME, PRODUCT_NAME } from "@/lib/brand";
import { NAV_ITEMS, NAV_SECTIONS } from "@/lib/constants";
import { Button } from "@/components/ui/Button";
import { DraftAnalyticaWatermark } from "@/components/brand/DraftAnalyticaWatermark";
import { LanguageToggle } from "@/components/layout/LanguageToggle";
import { useI18n } from "@/lib/i18n";

type DrawerItem = {
  href: string;
  label: string;
  labelKey: string;
  icon: ComponentType<{ className?: string }>;
  section?: keyof typeof NAV_SECTIONS;
};

const iconMap = {
  BookOpen,
  CalendarCheck,
  Database,
  Download,
  History,
  Home,
  ListOrdered,
  MessageSquare,
  Network,
  Shield,
  SlidersHorizontal,
  Swords,
  Target,
  Trophy,
  Users,
  CreditCard,
  UserCircle
};

const drawerItems: DrawerItem[] = NAV_ITEMS.map((item) => ({
  href: item.href,
  label: item.label,
  labelKey: item.labelKey,
  icon: iconMap[item.icon as keyof typeof iconMap],
  section: item.section
}));

export function MobileNavDrawer() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [user, setUser] = useState<BetaUser | null>(null);
  const { t } = useI18n();

  useEffect(() => {
    setUser(getStoredUser());
  }, []);

  useEffect(() => {
    if (!open) return;
    setUser(getStoredUser());
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  function logout() {
    clearSession();
    window.location.href = "/";
  }

  function openFeedback() {
    window.dispatchEvent(new Event("wc2026:open-feedback"));
    setOpen(false);
  }

  return (
    <div className="lg:hidden">
      <button
        onClick={() => setOpen(true)}
        className="inline-flex h-11 w-11 items-center justify-center rounded-xl border border-line bg-white/[0.05] text-white transition hover:bg-white/[0.1]"
        aria-label="Abrir menu de navegacion"
        aria-expanded={open}
      >
        <Menu className="h-5 w-5" />
      </button>

      {open ? (
        <div className="fixed inset-0 z-[9999] isolate">
          <button
            className="absolute inset-0 z-0 bg-black/80 backdrop-blur-md"
            aria-label="Cerrar menu"
            onClick={() => setOpen(false)}
          />
          <aside
            className="absolute left-0 top-0 z-10 flex h-[100dvh] w-[min(88vw,380px)] flex-col overflow-hidden border-r border-line bg-command-950 shadow-glow sm:w-[min(420px,90vw)]"
            role="dialog"
            aria-modal="true"
            aria-label="Navegacion movil"
          >
            <div className="sticky top-0 z-10 border-b border-line bg-command-950/96 p-5 backdrop-blur-xl">
              <div className="flex items-start justify-between gap-4">
                <div className="min-w-0">
                  <p className="text-xs font-bold uppercase tracking-[0.2em] text-cyan-200">by {COMPANY_NAME}</p>
                  <h2 className="mt-1 text-xl font-black leading-tight text-white">{PRODUCT_NAME}</h2>
                  <p className="mt-1 text-xs text-slate-500">Especial Mundial 2026</p>
                </div>
                <button
                  onClick={() => setOpen(false)}
                  className="grid h-11 w-11 shrink-0 place-items-center rounded-xl border border-line bg-white/[0.04] text-slate-300 transition hover:bg-white/[0.1] hover:text-white"
                  aria-label="Cerrar menu de navegacion"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto px-5 py-4">
              <div className="rounded-3xl border border-cyan-300/20 bg-gradient-to-br from-cyan-400/12 to-blue-600/10 p-4">
                <p className="text-xs font-bold uppercase tracking-[0.18em] text-cyan-200">Acciones rapidas</p>
                <div className="mt-3 grid gap-2">
                  <QuickAction href="/simulator" icon={Trophy} label="Simulador Mundial 2026" onClose={() => setOpen(false)} />
                  <QuickAction href="/rankings" icon={BarChart3} label="Ver rankings" onClose={() => setOpen(false)} />
                  <QuickAction href="/results" icon={CalendarCheck} label={t("nav.results")} onClose={() => setOpen(false)} />
                  <QuickAction href="/pricing" icon={CreditCard} label="World Cup Pass" onClose={() => setOpen(false)} />
                  <button
                    onClick={openFeedback}
                    className="flex min-h-12 items-center gap-3 rounded-2xl border border-line bg-white/[0.05] px-3 py-3 text-left text-sm font-bold text-slate-100 transition hover:bg-white/[0.1]"
                  >
                    <MessageSquare className="h-4 w-4 shrink-0 text-gold" />
                    Enviar feedback
                  </button>
                </div>
              </div>

              <div className="mt-5 space-y-5">
                {Object.entries(NAV_SECTIONS).map(([section, title]) => (
                  <NavigationGroup
                    key={section}
                    title={t(`nav.sections.${section}`, title)}
                    items={drawerItems.filter((item) => item.section === section)}
                    pathname={pathname}
                    onClose={() => setOpen(false)}
                    translateLabel={t}
                  />
                ))}
              </div>
            </div>

            <div className="sticky bottom-0 border-t border-line bg-command-950/96 p-5 backdrop-blur-xl">
              <div className="mb-3">
                <LanguageToggle />
              </div>
              {user ? (
                <div className="mb-3 rounded-2xl border border-line bg-white/[0.04] p-3">
                  <p className="truncate text-sm font-bold text-white">{user.display_name || user.username}</p>
                  <p className="mt-1 text-xs uppercase tracking-[0.16em] text-slate-500">
                    {user.plan === "premium" || user.plan === "pro" || user.plan === "pro_world_cup_pass" || user.plan === "admin"
                      ? "Acceso completo activo"
                      : "World Cup Pass"}
                  </p>
                </div>
              ) : null}
              {user ? (
                <Button variant="secondary" className="min-h-11 w-full" onClick={logout}>
                  <LogOut className="h-4 w-4" />
                  Cerrar sesion
                </Button>
              ) : null}
              <DraftAnalyticaWatermark variant="subtle" className="mt-4 text-center" />
            </div>
          </aside>
        </div>
      ) : null}
    </div>
  );
}

function QuickAction({
  href,
  icon: Icon,
  label,
  onClose
}: {
  href: string;
  icon: ComponentType<{ className?: string }>;
  label: string;
  onClose: () => void;
}) {
  return (
    <Link
      href={href}
      onClick={onClose}
      className="flex min-h-12 items-center gap-3 rounded-2xl border border-line bg-white/[0.05] px-3 py-3 text-sm font-bold text-slate-100 transition hover:bg-white/[0.1]"
    >
      <Icon className="h-4 w-4 shrink-0 text-cyan-200" />
      <span className="leading-5">{label}</span>
    </Link>
  );
}

function NavigationGroup({
  title,
  items,
  pathname,
  onClose,
  translateLabel
}: {
  title: string;
  items: DrawerItem[];
  pathname: string;
  onClose: () => void;
  translateLabel: (key: string, fallback?: string) => string;
}) {
  return (
    <section className="rounded-3xl border border-line bg-white/[0.035] p-3">
      <p className="px-2 pb-2 text-xs font-bold uppercase tracking-[0.18em] text-slate-500">{title}</p>
      <div className="space-y-1">
        {items.map((item) => {
          const Icon = item.icon;
          const active = pathname === item.href || pathname.startsWith(item.href);
          return (
            <Link
              key={`${title}-${item.href}`}
              href={item.href}
              onClick={onClose}
              className={clsx(
                "flex min-h-11 items-center gap-3 rounded-2xl px-3 py-2.5 text-sm font-semibold transition",
                active
                  ? "border border-cyan-300/25 bg-cyan-400/12 text-cyan-100"
                  : "text-slate-300 hover:bg-white/[0.06] hover:text-white"
              )}
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span className="leading-5">{translateLabel(item.labelKey, item.label)}</span>
            </Link>
          );
        })}
      </div>
    </section>
  );
}
