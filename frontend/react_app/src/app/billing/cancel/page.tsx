"use client";

import { XCircle } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { SUPPORT_EMAIL, SUPPORT_MAILTO } from "@/lib/brand";

export default function BillingCancelPage() {
  return (
    <main className="mx-auto grid min-h-screen max-w-2xl place-items-center px-5">
      <div className="rounded-2xl border border-line bg-command-950/82 p-7 text-center shadow-glow">
        <XCircle className="mx-auto h-12 w-12 text-slate-400" />
        <h1 className="mt-4 text-2xl font-black text-white">Pago cancelado</h1>
        <p className="mt-2 text-sm leading-6 text-slate-300">
          No se realizo ningun cargo. Puedes volver a pricing cuando quieras completar el World Cup Pass.
        </p>
        <p className="mt-2 text-sm leading-6 text-slate-400">
          Soporte:{" "}
          <a className="font-bold text-cyan-100 hover:text-white" href={SUPPORT_MAILTO}>
            {SUPPORT_EMAIL}
          </a>
        </p>
        <Button className="mt-6" onClick={() => (window.location.href = "/pricing")}>
          Volver a pricing
        </Button>
      </div>
    </main>
  );
}
