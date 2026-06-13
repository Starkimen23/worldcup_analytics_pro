"use client";

import { Lock } from "lucide-react";
import { useEffect, useState } from "react";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { getBillingStatus, type BillingStatus } from "@/lib/api";
import { getStoredToken } from "@/lib/auth";
import { SUPPORT_EMAIL, SUPPORT_MAILTO } from "@/lib/brand";
import { canAccessFeature, FEATURE_MIN_PLAN, getMockPlan, normalizePlanName, PLAN_LABELS, type FeatureKey, type PlanName } from "@/lib/plans";

export function FeatureGate({
  feature,
  children
}: {
  feature: FeatureKey;
  children: React.ReactNode;
}) {
  const [plan, setPlan] = useState<PlanName>("premium");
  const [billingStatus, setBillingStatus] = useState<BillingStatus | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    async function loadStatus() {
      if (!getStoredToken()) {
        const fallback = getMockPlan();
        if (active) {
          setPlan(fallback);
          setLoading(false);
        }
        return;
      }
      try {
        const status = await getBillingStatus();
        if (!active) return;
        setBillingStatus(status);
        setPlan(normalizePlanName(status.plan));
      } catch {
        if (active) setPlan(getMockPlan());
      } finally {
        if (active) setLoading(false);
      }
    }
    loadStatus();
    return () => {
      active = false;
    };
  }, [feature]);

  if (loading) {
    return <Alert title="Validando acceso">Estamos revisando tu World Cup Pass.</Alert>;
  }

  if (billingStatus?.has_pro_access || canAccessFeature(plan, feature)) return <>{children}</>;

  const requiredPlan = FEATURE_MIN_PLAN[feature];
  return (
    <div className="space-y-6">
      <Alert title="Funcion premium bloqueada" kind="warning">
        Esta seccion requiere {PLAN_LABELS[requiredPlan]}. Tu acceso actual es {PLAN_LABELS[plan]}.
      </Alert>
      <div className="rounded-2xl border border-line bg-white/[0.035] p-6">
        <div className="flex items-start gap-4">
          <div className="grid h-12 w-12 shrink-0 place-items-center rounded-xl border border-gold/40 bg-gold/10 text-gold">
            <Lock className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-xl font-black text-white">Upgrade requerido</h2>
            <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-300">
              Compra el World Cup Pass para desbloquear simulador completo, xG, heatmaps, Data Explorer,
              jugadores, selecciones y exportaciones ligeras hasta el 20 de julio de 2026.
              Si tu acceso no se refleja, escribe a{" "}
              <a className="font-bold text-cyan-100 hover:text-white" href={SUPPORT_MAILTO}>{SUPPORT_EMAIL}</a>.
            </p>
            <Button
              className="mt-4"
              onClick={() => {
                window.location.href = getStoredToken() ? "/pricing" : "/login?next=/pricing";
              }}
            >
              Ver World Cup Pass
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
