"use client";

import { useEffect, useState } from "react";
import { Check, CreditCard, Lock } from "lucide-react";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { LanguageToggle } from "@/components/layout/LanguageToggle";
import { createCheckoutSession, getBillingStatus, type BillingStatus } from "@/lib/api";
import { getStoredToken } from "@/lib/auth";
import { PRODUCT_NAME, SUPPORT_EMAIL, SUPPORT_MAILTO } from "@/lib/brand";
import { useI18n } from "@/lib/i18n";

export default function PricingPage() {
  const { t } = useI18n();
  const [status, setStatus] = useState<BillingStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [checkoutLoading, setCheckoutLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!getStoredToken()) {
      setLoading(false);
      return;
    }
    getBillingStatus()
      .then(setStatus)
      .catch(() => setStatus(null))
      .finally(() => setLoading(false));
  }, []);

  async function startCheckout() {
    setError(null);
    if (!getStoredToken()) {
      window.location.href = "/login?next=/pricing";
      return;
    }
    if (status?.has_pro_access) return;
    setCheckoutLoading(true);
    try {
      const session = await createCheckoutSession();
      window.location.href = session.url;
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo preparar el acceso.");
      setCheckoutLoading(false);
    }
  }

  return (
    <main className="mx-auto min-h-screen max-w-6xl px-5 py-10 text-[rgb(var(--ink))]">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
        <div className="max-w-3xl">
          <p className="text-xs font-bold uppercase text-blue-700">{PRODUCT_NAME}</p>
          <h1 className="mt-3 text-4xl font-black text-[rgb(var(--ink))]">{t("pricing.title")}</h1>
          <p className="mt-3 text-base leading-7 text-[rgb(var(--muted))]">
            {t("pricing.subtitle")}
          </p>
        </div>
        <LanguageToggle />
      </div>

      {error ? (
        <div className="mt-6">
          <Alert title="No se pudo preparar el acceso" kind="error">{error}</Alert>
        </div>
      ) : null}

      <div className="mt-8 grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader title="Free" subtitle="Gratis para explorar la metodologia y una vista sample." />
          <div className="text-3xl font-black text-[rgb(var(--ink))]">$0 MXN</div>
          <FeatureList
            items={[
              "Rankings limitados",
              "Predictor demo",
              "Metodologia",
              "Vista sample del producto"
            ]}
          />
          <Button variant="secondary" className="mt-6 w-full" onClick={() => (window.location.href = "/dashboard")}>
            {t("pricing.free")}
          </Button>
        </Card>

        <Card className="border-gold/50 bg-gold/10">
          <CardHeader title="World Cup Pass" subtitle="Acceso completo hasta 20 de julio de 2026." />
          <div className="flex items-end gap-2">
            <span className="text-4xl font-black text-[rgb(var(--ink))]">$149</span>
            <span className="pb-1 text-sm font-bold text-slate-700">MXN pago unico</span>
          </div>
          <FeatureList
            items={[
              "Simulador completo",
              "Simulador de Partido completo",
              "xG y heatmap de marcadores",
              "Bracket de 16avos",
              "Rankings y grupos oficiales",
              "Escenarios y exportaciones ligeras"
            ]}
          />
          <Button className="mt-6 w-full" variant="gold" disabled={loading || checkoutLoading || status?.has_pro_access} onClick={startCheckout}>
            {status?.has_pro_access ? (
              <>
                <Check className="h-4 w-4" />
                {t("pricing.hasAccess")}
              </>
            ) : getStoredToken() ? (
              <>
                <CreditCard className="h-4 w-4" />
                {checkoutLoading ? t("pricing.preparing") : t("pricing.buy")}
              </>
            ) : (
              <>
                <Lock className="h-4 w-4" />
                {t("pricing.signInToBuy")}
              </>
            )}
          </Button>
        </Card>
      </div>
      <p className="mt-6 text-center text-sm text-[rgb(var(--muted))]">
        Soporte:{" "}
        <a className="font-bold text-blue-700 hover:text-blue-900" href={SUPPORT_MAILTO}>
          {SUPPORT_EMAIL}
        </a>
      </p>
    </main>
  );
}

function FeatureList({ items }: { items: string[] }) {
  return (
    <ul className="mt-5 space-y-3">
      {items.map((item) => (
        <li key={item} className="flex items-start gap-3 text-sm text-[rgb(var(--ink))]">
          <Check className="mt-0.5 h-4 w-4 shrink-0 text-blue-700" />
          <span>{item}</span>
        </li>
      ))}
    </ul>
  );
}
