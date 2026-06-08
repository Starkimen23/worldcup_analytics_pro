"use client";

import { usePathname } from "next/navigation";
import { AuthGuard } from "@/components/auth/AuthGuard";
import { FeedbackButton } from "@/components/feedback/FeedbackButton";
import { Sidebar } from "@/components/layout/Sidebar";
import { Topbar } from "@/components/layout/Topbar";
import { DraftAnalyticaWatermark } from "@/components/brand/DraftAnalyticaWatermark";

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const publicRoutes = ["/", "/login", "/register", "/pricing", "/wc2026-pass", "/billing/cancel"];

  if (publicRoutes.includes(pathname)) {
    return <div className="min-h-screen">{children}</div>;
  }

  return (
    <AuthGuard>
      <div className="min-h-screen">
        <Sidebar />
        <div className="lg:pl-72">
          <Topbar />
          <main className="mx-auto w-full max-w-[1500px] px-4 py-8 lg:px-8">
            {children}
            <footer className="mt-10">
              <DraftAnalyticaWatermark variant="footer" />
            </footer>
          </main>
        </div>
        <FeedbackButton />
      </div>
    </AuthGuard>
  );
}