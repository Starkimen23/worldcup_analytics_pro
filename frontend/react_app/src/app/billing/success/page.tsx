"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle, Clock } from "lucide-react";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { getBillingStatus, type BillingStatus } from "@/lib/api";
import { SUPPORT_EMAIL, SUPPORT_MAILTO } from "@/lib/brand";

export default function BillingSuccessPage() {
  const [status, setStatus] = useState<BillingStatus | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    async function pollStatus() {
      for (let attempt = 0; attempt < 4; attempt += 1) {
        try {
          const nextStatus = await getBillingStatus();
          if (cancelled) return;
          setStatus(nextStatus);
          if (nextStatus.has_pro_access) break;
        } catch {
          if (cancelled) return;
        }
        await new Promise((resolve) => setTimeout(resolve, 1500));
      }
      if (!cancelled) setLoading(false);
    }
    pollStatus();
    return () => {
      cancelled = true;
    };
  }, []);

  const active = Boolean(status?.has_pro_access);

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <Alert title={loading ? "Confirmando pago..." : active ? "Acceso activado" : "Tu pago aun esta procesandose"} kind={active ? "success" : "info"}>
        {active
          ? `Tu World Cup Pass esta activo hasta ${status?.access_expires_at || "2026-07-20"}.`
          : "Stripe redirigio correctamente, pero el acceso solo se activa cuando el webhook confirma el pago."}
      </Alert>
      <div className="rounded-2xl border border-line bg-white/[0.04] p-6">
        <div className="flex items-start gap-4">
          {active ? <CheckCircle className="h-8 w-8 text-green-300" /> : <Clock className="h-8 w-8 text-cyan-200" />}
          <div>
            <h1 className="text-2xl font-black text-white">{active ? "World Cup Pass listo" : "Confirmacion en curso"}</h1>
            <p className="mt-2 text-sm leading-6 text-slate-300">
              Esta pagina no otorga acceso directamente. La fuente de verdad es Supabase actualizado por el webhook de Stripe.
            </p>
            <p className="mt-2 text-sm leading-6 text-slate-400">
              Si el acceso tarda en reflejarse, escribe a{" "}
              <a className="font-bold text-cyan-100 hover:text-white" href={SUPPORT_MAILTO}>
                {SUPPORT_EMAIL}
              </a>
              .
            </p>
            <div className="mt-5 flex flex-wrap gap-3">
              <Link href="/account">
                <Button>Ver mi cuenta</Button>
              </Link>
              <Link href="/simulator">
                <Button variant="secondary">Ir al simulador</Button>
              </Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
