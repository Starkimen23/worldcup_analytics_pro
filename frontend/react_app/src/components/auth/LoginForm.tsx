"use client";

import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowRight, Lock } from "lucide-react";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { clearSession, fetchCurrentUser, loginBeta, type BetaUser } from "@/lib/auth";
import { DraftAnalyticaWatermark } from "@/components/brand/DraftAnalyticaWatermark";
import { LanguageToggle } from "@/components/layout/LanguageToggle";
import { PRODUCT_NAME } from "@/lib/brand";
import { useI18n } from "@/lib/i18n";

export function LoginForm() {
  const router = useRouter();
  const search = useSearchParams();
  const { t } = useI18n();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sessionMessage, setSessionMessage] = useState<string | null>(null);
  const [validUser, setValidUser] = useState<BetaUser | null>(null);

  useEffect(() => {
    let active = true;
    fetchCurrentUser()
      .then((user) => {
        if (active) setValidUser(user);
      })
      .catch(() => {
        if (active) setValidUser(null);
      });
    return () => {
      active = false;
    };
  }, []);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    setSessionMessage(null);
    try {
      await loginBeta(username, password);
      router.replace(search.get("next") || search.get("redirect") || "/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo iniciar sesion.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="w-full max-w-md rounded-[2rem] border border-line bg-command-950/82 p-7 shadow-glow backdrop-blur-2xl">
      <div className="mb-6 flex items-start justify-between gap-4">
        <div className="grid h-14 w-14 place-items-center rounded-2xl bg-gradient-to-br from-blue-600 to-cyan-400 text-white shadow-glow">
          <Lock className="h-6 w-6" />
        </div>
        <LanguageToggle compact />
      </div>
      <p className="text-xs font-bold uppercase tracking-[0.2em] text-cyan-200">{t("auth.loginKicker")}</p>
      <h1 className="mt-2 text-3xl font-black text-white">{PRODUCT_NAME}</h1>
      <p className="mt-3 text-sm leading-6 text-slate-400">
        {t("auth.loginHelp")}
      </p>
      <div className="mt-4">
        <DraftAnalyticaWatermark variant="badge" />
      </div>
      {validUser ? (
        <button
          type="button"
          onClick={() => router.push("/dashboard")}
          className="mt-5 flex w-full items-center justify-between rounded-2xl border border-cyan-300/25 bg-cyan-400/10 px-4 py-3 text-sm font-bold text-cyan-100 transition hover:bg-cyan-400/16"
        >
          <span>{t("auth.continueDashboard")}</span>
          <ArrowRight className="h-4 w-4" />
        </button>
      ) : null}
      <div className="mt-6 space-y-4">
        <label className="space-y-2">
          <span className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">{t("auth.user")}</span>
          <Input value={username} onChange={(event) => setUsername(event.target.value)} autoComplete="username" />
        </label>
        <label className="space-y-2">
          <span className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">{t("auth.password")}</span>
          <Input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" />
        </label>
      </div>
      {error ? (
        <div className="mt-4">
          <Alert title="No se pudo iniciar sesion" kind="error">{error}</Alert>
        </div>
      ) : null}
      <Button className="mt-6 w-full" disabled={loading}>
        {loading ? t("auth.loggingIn") : t("auth.loginButton")}
      </Button>
      <button
        type="button"
        onClick={() => {
          clearSession();
          setValidUser(null);
          setSessionMessage(t("auth.sessionCleared"));
        }}
        className="mt-4 w-full rounded-xl border border-line bg-white/[0.03] px-4 py-2 text-sm font-semibold text-slate-300 transition hover:bg-white/[0.08] hover:text-white"
      >
        {t("auth.clearSession")}
      </button>
      {sessionMessage ? <p className="mt-3 text-center text-xs text-cyan-200">{sessionMessage}</p> : null}
    </form>
  );
}
