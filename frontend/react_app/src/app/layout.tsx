import type { Metadata } from "next";
import "@/styles/globals.css";
import { AppShell } from "@/components/layout/AppShell";
import { LanguageProvider } from "@/lib/i18n";

export const metadata: Metadata = {
  title: "Harold Castro Chavez | Data Analyst & Associate Data Scientist",
  description:
    "Portafolio profesional de Harold Castro Chavez: Data Science, Machine Learning (XGBoost, K-Means, Softmax, Poisson), PySpark, SQL BigQuery, Looker y sistemas analiticos en produccion.",
  metadataBase: new URL("https://harold.draftanalytica.com")
};

const accessibilityBootstrap = `
  try {
    var root = document.documentElement;
    var contrast = localStorage.getItem("draft_analytica_high_contrast");
    var fontSize = localStorage.getItem("draft_analytica_font_size");
    root.dataset.theme = "light";
    root.dataset.contrast = contrast === "true" ? "high" : "normal";
    root.dataset.fontSize = fontSize === "large" ? "large" : "normal";
  } catch (_) {}
`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es" data-theme="light" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: accessibilityBootstrap }} />
      </head>
      <body className="bg-white text-slate-900 antialiased">
        <LanguageProvider>
          <AppShell>{children}</AppShell>
        </LanguageProvider>
      </body>
    </html>
  );
}
