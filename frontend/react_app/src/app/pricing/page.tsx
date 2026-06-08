"use client";

import { useEffect, useState } from "react";
import { Check, CreditCard, Lock } from "lucide-react";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { createCheckoutSession, getBillingStatus, type BillingStatus } from "@/lib/api";
import { getStoredToken } from "@/lib/auth";
import { PRODUCT_NAME } from "@/lib/brand";

export default function PricingPage() {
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
    <main className="mx-auto min-h-screen max-w-6xl px-5 py-10">
      <div className="max-w-3xl">
        <p className="text-xs font-bold uppercase tracking-[0.2em] text-cyan-200">{PRODUCT_NAME}</p>
        <h1 className="mt-3 text-4xl font-black text-white">DraftAnalytica WC2026 World Cup Pass</h1>
        <p className="mt-3 text-base leading-7 text-slate-300">
          Pago unico para desbloquear la experiencia completa del Mundial 2026 hasta el 20 de julio de 2026.
        </p>
      </div>

      {error ? (
        <div className="mt-6">
          <Alert title="No se pudo preparar el acceso" kind="error">{error}</Alert>
        </div>
      ) : null}

      <div className="mt-8 grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader title="Free" subtitle="Gratis para explorar la metodologia y una vista sample." />
          <div className="text-3xl font-black text-white">$0 MXN</div>
          <FeatureList
            items={[
              "Rankings limitados",
              "Predictor demo",
              "Metodologia",
              "Vista sample del producto"
            ]}
          />
          <Button variant="secondary" className="mt-6 w-full" onClick={() => (window.location.href = "/dashboard")}>
            Continuar gratis
          </Button>
        </Card>

        <Card className="border-gold/50 bg-gold/10">
          <CardHeader title="World Cup Pass" subtitle="Acceso completo hasta 20 de julio de 2026." />
          <div className="flex items-end gap-2">
            <span className="text-4xl font-black text-white">$149</span>
            <span className="pb-1 text-sm font-bold text-gold">MXN pago unico</span>
          </div>
          <FeatureList
            items={[
              "Simulador completo",
              "Simulador de Partido completo",
              "xG y heatmap de marcadores",
              "Data Explorer",
              "Jugadores y selecciones",
              "Reportes y escenarios disponibles"
            ]}
          />
          <Button className="mt-6 w-full" variant="gold" disabled={loading || checkoutLoading || status?.has_pro_access} onClick={startCheckout}>
            {status?.has_pro_access ? (
              <>
                <Check className="h-4 w-4" />
                Ya tienes acceso completo
              </>
            ) : getStoredToken() ? (
              <>
                <CreditCard className="h-4 w-4" />
                {checkoutLoading ? "Preparando acceso..." : "Comprar World Cup Pass"}
              </>
            ) : (
              <>
                <Lock className="h-4 w-4" />
                Iniciar sesion para comprar
              </>
            )}
          </Button>
        </Card>
      </div>
    </main>
  );
}

function FeatureList({ items }: { items: string[] }) {
  return (
    <ul className="mt-5 space-y-3">
      {items.map((item) => (
        <li key={item} className="flex items-start gap-3 text-sm text-slate-200">
          <Check className="mt-0.5 h-4 w-4 shrink-0 text-cyan-200" />
          <span>{item}</span>
        </li>
      ))}
    </ul>
  );
}
