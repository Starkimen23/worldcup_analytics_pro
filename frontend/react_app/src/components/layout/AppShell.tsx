"use client";

import { usePathname } from "next/navigation";
import { Sidebar } from "@/components/layout/Sidebar";
import { Topbar } from "@/components/layout/Topbar";
import { BrandWatermark } from "@/components/brand/BrandWatermark";
import { AccessibilityControls } from "@/components/layout/AccessibilityControls";

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const portfolioRoutes = ["/", "/cv", "/login", "/register", "/pricing", "/wc2026-pass", "/billing/success", "/billing/cancel"];

  if (portfolioRoutes.includes(pathname)) {
    return (
      <div className="min-h-screen bg-white text-slate-900">
        {pathname === "/" ? null : (
          <div className="no-print fixed right-4 top-4 z-50">
            <AccessibilityControls compact />
          </div>
        )}
        {children}
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50/70 text-slate-900">
      <Sidebar />
      <div className="lg:pl-72">
        <Topbar />
        <main className="mx-auto w-full max-w-[1500px] px-4 py-8 lg:px-8">
          {children}
          <footer className="mt-10">
            <BrandWatermark variant="footer" />
          </footer>
        </main>
      </div>
    </div>
  );
}
