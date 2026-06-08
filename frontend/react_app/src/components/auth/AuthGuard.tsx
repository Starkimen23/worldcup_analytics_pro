"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Alert } from "@/components/ui/Alert";
import { fetchCurrentUser, getBetaStatus, type BetaUser } from "@/lib/auth";

export function AuthGuard({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [ready, setReady] = useState(false);
  const [enabled, setEnabled] = useState(false);
  const [user, setUser] = useState<BetaUser | null>(null);

  useEffect(() => {
    let active = true;
    async function checkAuth() {
      const status = await getBetaStatus();
      if (!active) return;
      setEnabled(status.enabled);
      if (!status.enabled) {
        setReady(true);
        return;
      }
      const current = await fetchCurrentUser();
      if (!active) return;
      if (!current) {
        router.replace("/");
        return;
      }
      setUser(current);
      setReady(true);
    }
    checkAuth();
    return () => {
      active = false;
    };
  }, [pathname, router]);

  if (!ready && enabled) {
    return (
      <main className="mx-auto grid min-h-screen max-w-3xl place-items-center px-6">
        <Alert title="Validando acceso beta">Estamos revisando tu sesion privada.</Alert>
      </main>
    );
  }

  if (enabled && !user) return null;
  return <>{children}</>;
}
