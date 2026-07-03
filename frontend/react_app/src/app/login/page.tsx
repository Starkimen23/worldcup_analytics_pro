import { Suspense } from "react";
import { LoginForm } from "@/components/auth/LoginForm";

export default function LoginPage() {
  return (
    <main className="grid min-h-screen place-items-center overflow-hidden bg-command-950 px-4 py-8">
      <Suspense fallback={<div className="text-sm text-slate-400">Cargando acceso...</div>}>
        <LoginForm />
      </Suspense>
    </main>
  );
}
