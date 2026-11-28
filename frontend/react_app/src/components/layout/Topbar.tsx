"use client";

import Link from "next/link";
import { ArrowLeft, ArrowUpRight, FileText } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { MobileNavDrawer } from "@/components/layout/MobileNavDrawer";
import { AUTHOR_NAME, GITHUB_URL, LINKEDIN_URL } from "@/lib/brand";
import { LanguageToggle } from "@/components/layout/LanguageToggle";
import { AccessibilityControls } from "@/components/layout/AccessibilityControls";

export function Topbar() {
  return (
    <header className="no-print sticky top-0 z-30 border-b border-slate-200 bg-white/90 px-4 py-3 shadow-sm backdrop-blur-xl lg:px-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <MobileNavDrawer />
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wider text-blue-600">{AUTHOR_NAME} — Live Data Lab</p>
            <h1 className="text-base font-black text-slate-900 sm:text-lg">WC2026 ML & Monte Carlo Case Study</h1>
          </div>
        </div>
        <div className="flex min-w-0 flex-wrap items-center justify-end gap-2">
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-bold text-slate-700 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Portafolio
          </Link>
          <Link
            href="/cv"
            className="hidden items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-bold text-slate-700 transition hover:border-blue-300 hover:text-blue-700 sm:inline-flex"
          >
            <FileText className="h-3.5 w-3.5" />
            CV
          </Link>
          <a
            href={LINKEDIN_URL}
            target="_blank"
            rel="noreferrer"
            className="hidden items-center gap-1 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-bold text-slate-700 transition hover:border-blue-300 hover:text-blue-700 md:inline-flex"
          >
            LinkedIn
            <ArrowUpRight className="h-3.5 w-3.5" />
          </a>
          <a
            href={GITHUB_URL}
            target="_blank"
            rel="noreferrer"
            className="hidden items-center gap-1 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-bold text-slate-700 transition hover:border-blue-300 hover:text-blue-700 md:inline-flex"
          >
            GitHub
            <ArrowUpRight className="h-3.5 w-3.5" />
          </a>
          <Badge variant="green" className="hidden xl:inline-flex">
            Public Demo
          </Badge>
          <AccessibilityControls compact />
          <LanguageToggle compact />
        </div>
      </div>
    </header>
  );
}
