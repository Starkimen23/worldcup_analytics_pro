"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  ArrowUpRight,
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
} from "lucide-react";
import { clsx } from "clsx";
import { AUTHOR_NAME, GITHUB_URL, LINKEDIN_URL } from "@/lib/brand";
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
  Home
};

export function Sidebar() {
  const pathname = usePathname();
  const { t } = useI18n();

  return (
    <aside className="no-print fixed inset-y-0 left-0 z-40 hidden h-[100dvh] w-72 flex-col border-r border-slate-200 bg-white/95 p-5 shadow-sm backdrop-blur-xl lg:flex">
      <Link
        href="/"
        className="mb-5 flex shrink-0 items-center gap-3 rounded-2xl border border-slate-200 bg-slate-50/80 p-3.5 transition hover:border-blue-300 hover:bg-blue-50/40"
      >
        <div className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-blue-600 text-sm font-black text-white shadow-glow">
          HC
        </div>
        <div className="min-w-0">
          <p className="truncate text-sm font-black text-slate-900">{AUTHOR_NAME}</p>
          <p className="truncate text-xs font-medium text-slate-500">Data Scientist & BI</p>
        </div>
      </Link>

      <div className="mb-4 flex shrink-0 items-center justify-between gap-2">
        <Badge variant="blue">Caso en vivo</Badge>
        <Badge variant="green">Acceso abierto</Badge>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto pr-1 pb-4">
        <nav className="space-y-5">
          {Object.entries(NAV_SECTIONS).map(([section, title]) => (
            <section key={section}>
              <p className="mb-2 px-2 text-[11px] font-bold uppercase tracking-wider text-slate-400">
                {t(`nav.sections.${section}`, title)}
              </p>
              <div className="space-y-1">
                {NAV_ITEMS.filter((item) => item.section === section).map((item) => {
                  const Icon = iconMap[item.icon as keyof typeof iconMap];
                  const active = item.href === "/" ? pathname === "/" : pathname === item.href || pathname.startsWith(item.href);
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={clsx(
                        "flex min-h-10 items-center gap-3 rounded-xl px-3 py-2 text-sm font-semibold transition",
                        active
                          ? "bg-blue-600 text-white shadow-[0_8px_20px_rgba(37,99,235,0.22)]"
                          : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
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

      <div className="mt-4 shrink-0 rounded-2xl border border-slate-200 bg-slate-50 p-4">
        <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">Perfil profesional</p>
        <div className="mt-3 flex flex-col gap-2">
          <a
            href={LINKEDIN_URL}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center justify-between rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold text-slate-800 transition hover:border-blue-300 hover:text-blue-700"
          >
            LinkedIn
            <ArrowUpRight className="h-3.5 w-3.5" />
          </a>
          <a
            href={GITHUB_URL}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center justify-between rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold text-slate-800 transition hover:border-blue-300 hover:text-blue-700"
          >
            GitHub
            <ArrowUpRight className="h-3.5 w-3.5" />
          </a>
        </div>
      </div>
    </aside>
  );
}
