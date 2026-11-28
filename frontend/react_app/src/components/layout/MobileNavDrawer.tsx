"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ComponentType } from "react";
import { useEffect, useState } from "react";
import {
  ArrowUpRight,
  BarChart3,
  BookOpen,
  CalendarCheck,
  Database,
  Download,
  History,
  Home,
  LayoutDashboard,
  ListOrdered,
  Menu,
  Network,
  Shield,
  SlidersHorizontal,
  Swords,
  Target,
  Trophy,
  Users,
  X
} from "lucide-react";
import { clsx } from "clsx";
import { AUTHOR_NAME, GITHUB_URL, LINKEDIN_URL } from "@/lib/brand";
import { NAV_ITEMS, NAV_SECTIONS } from "@/lib/constants";
import { BrandWatermark } from "@/components/brand/BrandWatermark";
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
  LayoutDashboard,
  ListOrdered,
  Network,
  Shield,
  SlidersHorizontal,
  Swords,
  Target,
  Trophy,
  Users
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
  const { t } = useI18n();

  useEffect(() => {
    if (!open) return;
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

  return (
    <div className="lg:hidden">
      <button
        onClick={() => setOpen(true)}
        className="inline-flex h-11 w-11 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-900 shadow-sm transition hover:border-blue-300"
        aria-label="Abrir menu de navegacion"
        aria-expanded={open}
      >
        <Menu className="h-5 w-5" />
      </button>

      {open ? (
        <div className="fixed inset-0 z-[9999] isolate">
          <button
            className="absolute inset-0 z-0 bg-slate-900/35 backdrop-blur-sm"
            aria-label="Cerrar menu"
            onClick={() => setOpen(false)}
          />
          <aside
            className="absolute left-0 top-0 z-10 flex h-[100dvh] w-[min(88vw,380px)] flex-col overflow-hidden border-r border-slate-200 bg-white shadow-2xl sm:w-[min(420px,90vw)]"
            role="dialog"
            aria-modal="true"
            aria-label="Navegacion movil"
          >
            <div className="sticky top-0 z-10 border-b border-slate-200 bg-white/95 p-5 backdrop-blur-xl">
              <div className="flex items-start justify-between gap-4">
                <div className="min-w-0">
                  <p className="text-xs font-bold uppercase tracking-wider text-blue-600">Portafolio Profesional</p>
                  <h2 className="mt-1 text-xl font-black leading-tight text-slate-900">{AUTHOR_NAME}</h2>
                  <p className="mt-1 text-xs text-slate-500">Data Analyst & Associate Data Scientist</p>
                </div>
                <button
                  onClick={() => setOpen(false)}
                  className="grid h-11 w-11 shrink-0 place-items-center rounded-xl border border-slate-200 bg-slate-50 text-slate-600 transition hover:text-slate-900"
                  aria-label="Cerrar menu de navegacion"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto px-5 py-4">
              <div className="rounded-2xl border border-blue-200 bg-blue-50/70 p-4">
                <p className="text-xs font-bold uppercase tracking-wider text-blue-700">Accesos directos</p>
                <div className="mt-3 grid gap-2">
                  <QuickAction href="/" icon={Home} label="Portafolio Principal" onClose={() => setOpen(false)} />
                  <QuickAction href="/cv" icon={BookOpen} label="Ver / Imprimir CV" onClose={() => setOpen(false)} />
                  <QuickAction href="/simulator" icon={Trophy} label="Simulador Mundial 2026" onClose={() => setOpen(false)} />
                  <QuickAction href="/rankings" icon={BarChart3} label="Ver rankings Elo / FIFA" onClose={() => setOpen(false)} />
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

            <div className="sticky bottom-0 border-t border-slate-200 bg-white/95 p-5 backdrop-blur-xl">
              <div className="mb-3 flex items-center justify-between gap-2">
                <LanguageToggle />
                <div className="flex gap-2">
                  <a
                    href={LINKEDIN_URL}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-bold text-slate-800"
                  >
                    LinkedIn
                    <ArrowUpRight className="h-3.5 w-3.5" />
                  </a>
                  <a
                    href={GITHUB_URL}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-bold text-slate-800"
                  >
                    GitHub
                    <ArrowUpRight className="h-3.5 w-3.5" />
                  </a>
                </div>
              </div>
              <BrandWatermark variant="subtle" className="mt-2 text-center" />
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
      className="flex min-h-11 items-center gap-3 rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm font-bold text-slate-900 transition hover:border-blue-300"
    >
      <Icon className="h-4 w-4 shrink-0 text-blue-600" />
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
    <section className="rounded-2xl border border-slate-200 bg-slate-50/70 p-3">
      <p className="px-2 pb-2 text-xs font-bold uppercase tracking-wider text-slate-500">{title}</p>
      <div className="space-y-1">
        {items.map((item) => {
          const Icon = item.icon;
          const active = item.href === "/" ? pathname === "/" : pathname === item.href || pathname.startsWith(item.href);
          return (
            <Link
              key={`${title}-${item.href}`}
              href={item.href}
              onClick={onClose}
              className={clsx(
                "flex min-h-11 items-center gap-3 rounded-xl px-3 py-2 text-sm font-semibold transition",
                active
                  ? "bg-blue-600 text-white shadow-sm"
                  : "text-slate-700 hover:bg-white hover:text-slate-900"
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
