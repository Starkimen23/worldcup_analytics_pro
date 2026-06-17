import type { Metadata } from "next";
import "@/styles/globals.css";
import { AppShell } from "@/components/layout/AppShell";
import { LanguageProvider } from "@/lib/i18n";

export const metadata: Metadata = {
  title: "Copa del Mundo 2026 by Draft Analytica",
  description: "Experiencia especial para seguir el Mundial 2026 con datos, simulacion y analisis, by Draft Analytica."
};

const accessibilityBootstrap = `
  try {
    var root = document.documentElement;
    var theme = localStorage.getItem("draft_analytica_theme");
    var contrast = localStorage.getItem("draft_analytica_high_contrast");
    var fontSize = localStorage.getItem("draft_analytica_font_size");
    root.dataset.theme = theme === "light" ? "light" : "dark";
    root.dataset.contrast = contrast === "true" ? "high" : "normal";
    root.dataset.fontSize = fontSize === "large" ? "large" : "normal";
  } catch (_) {}
`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: accessibilityBootstrap }} />
      </head>
      <body>
        <LanguageProvider>
          <AppShell>{children}</AppShell>
        </LanguageProvider>
      </body>
    </html>
  );
}
