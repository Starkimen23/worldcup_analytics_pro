"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ShieldCheck } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { getBillingStatus, type BillingStatus } from "@/lib/api";
import { getStoredUser } from "@/lib/auth";
import { SUPPORT_EMAIL, SUPPORT_MAILTO } from "@/lib/brand";

export default function AccountPage() {
  const [status, setStatus] = useState<BillingStatus | null>(null);

  useEffect(() => {
    getBillingStatus().then(setStatus).catch(() => setStatus(null));
  }, []);

  const user = getStoredUser();
  const active = Boolean(status?.has_pro_access);

  return (
    <div className="space-y-8">
      <PageHeader
        badge="Cuenta"
        title="Mi acceso"
        subtitle="Estado real de plan y World Cup Pass segun backend y Supabase."
      />
      <Card>
        <CardHeader
          title={user?.display_name || status?.display_name || "Usuario"}
          subtitle={user?.username || status?.username || "Sesion activa"}
          action={<Badge variant={active ? "green" : "slate"}>{active ? "Activo" : "Free"}</Badge>}
        />
        <div className="grid gap-4 md:grid-cols-3">
          <Info label="Plan actual" value={status?.plan || user?.plan || "free"} />
          <Info label="Estado" value={status?.plan_status || user?.plan_status || "inactive"} />
          <Info label="Expira" value={status?.access_expires_at || user?.access_expires_at || "Sin acceso Pro activo"} />
        </div>
        <div className="mt-6 flex items-start gap-3 rounded-2xl border border-line bg-white/[0.04] p-4">
          <ShieldCheck className="h-5 w-5 shrink-0 text-cyan-200" />
          <div>
            <p className="font-bold text-white">{active ? "World Cup Pass activo" : "World Cup Pass no activo"}</p>
            <p className="mt-1 text-sm leading-6 text-slate-300">
              {active
                ? "Tienes acceso a simulador completo, Match Center, Data Explorer, jugadores, selecciones y exportaciones ligeras."
                : "Compra el pass para desbloquear la experiencia completa del Mundial 2026."}
            </p>
            <p className="mt-2 text-sm leading-6 text-slate-400">
              Soporte:{" "}
              <a className="font-bold text-cyan-100 hover:text-white" href={SUPPORT_MAILTO}>
                {SUPPORT_EMAIL}
              </a>
            </p>
            {!active ? (
              <Link href="/pricing">
                <Button className="mt-4">Ver World Cup Pass</Button>
              </Link>
            ) : null}
          </div>
        </div>
      </Card>
    </div>
  );
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-line bg-white/[0.035] p-4">
      <p className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">{label}</p>
      <p className="mt-2 break-words text-sm font-bold text-white">{value}</p>
    </div>
  );
}
