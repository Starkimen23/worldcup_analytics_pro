"use client";

import Link from "next/link";
import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { UserPlus } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { LanguageToggle } from "@/components/layout/LanguageToggle";
import { registerBeta } from "@/lib/auth";
import { PRODUCT_NAME, SUPPORT_EMAIL, SUPPORT_MAILTO } from "@/lib/brand";
import { useI18n } from "@/lib/i18n";

export function RegisterForm() {
  return (
    <Suspense fallback={<div className="text-sm text-[rgb(var(--muted))]">Cargando registro...</div>}>
      <RegisterFormInner />
    </Suspense>
  );
}

function RegisterFormInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { t } = useI18n();
  const next = searchParams.get("next") || "/pricing";

  const [displayName, setDisplayName] = useState("");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);

    try {
      await registerBeta(username, email, password, displayName);
      router.push(next);
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo crear la cuenta.");
      setSubmitting(false);
    }
  }

  return (
    <div className="w-full max-w-md rounded-lg border border-line bg-command-850 p-6 shadow-glass backdrop-blur">
      <div className="mb-6">
        <div className="flex items-start justify-between gap-4">
          <p className="text-xs font-black uppercase text-blue-700">
            {PRODUCT_NAME}
          </p>
          <LanguageToggle compact />
        </div>
        <h1 className="mt-3 text-3xl font-black text-[rgb(var(--ink))]">{t("auth.registerTitle")}</h1>
        <p className="mt-2 text-sm leading-6 text-[rgb(var(--muted))]">
          {t("auth.registerHelp")}
        </p>
      </div>

      {error ? (
        <div className="mb-4 rounded-2xl border border-red-400/30 bg-red-500/10 px-4 py-3 text-sm text-red-100">
          {error}
        </div>
      ) : null}

      <form className="space-y-4" onSubmit={onSubmit}>
        <label className="block">
          <span className="mb-2 block text-xs font-bold uppercase text-[rgb(var(--muted))]">
            {t("auth.name")}
          </span>
          <Input
            value={displayName}
            onChange={(event) => setDisplayName(event.target.value)}
            placeholder="Tu nombre"
            autoComplete="name"
          />
        </label>

        <label className="block">
          <span className="mb-2 block text-xs font-bold uppercase text-[rgb(var(--muted))]">
            {t("auth.user")}
          </span>
          <Input
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            placeholder="usuario"
            autoComplete="username"
            required
          />
          <p className="mt-2 text-xs text-[rgb(var(--muted))]">
            Usa letras, números, punto, guion o guion bajo.
          </p>
        </label>

        <label className="block">
          <span className="mb-2 block text-xs font-bold uppercase text-[rgb(var(--muted))]">
            {t("auth.email")}
          </span>
          <Input
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="tu@email.com"
            autoComplete="email"
            required
          />
        </label>

        <label className="block">
          <span className="mb-2 block text-xs font-bold uppercase text-[rgb(var(--muted))]">
            {t("auth.password")}
          </span>
          <Input
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            placeholder="Mínimo 8 caracteres"
            autoComplete="new-password"
            required
            minLength={8}
          />
        </label>

        <Button type="submit" className="w-full" variant="gold" disabled={submitting}>
          <UserPlus className="h-4 w-4" />
          {submitting ? t("auth.creatingAccount") : t("auth.createAccount")}
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-[rgb(var(--muted))]">
        {t("auth.hasAccount")}{" "}
        <Link href={`/login?next=${encodeURIComponent(next)}`} className="font-bold text-blue-700 hover:text-blue-900">
          {t("auth.signIn")}
        </Link>
      </p>

      <p className="mt-5 text-center text-xs leading-5 text-[rgb(var(--muted))]">
        Draft Analytica no ofrece servicios de apuestas. El pase da acceso a herramientas de análisis,
        visualización y comprensión del fútbol.
      </p>
      <p className="mt-3 text-center text-xs leading-5 text-[rgb(var(--muted))]">
        Soporte:{" "}
        <a className="font-bold text-blue-700 hover:text-blue-900" href={SUPPORT_MAILTO}>
          {SUPPORT_EMAIL}
        </a>
      </p>
    </div>
  );
}
