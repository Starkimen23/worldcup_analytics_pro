"use client";

import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowRight, KeyRound, LoaderCircle, Lock, Mail } from "lucide-react";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import {
  clearSession,
  confirmPasswordReset,
  fetchCurrentUser,
  loginBeta,
  requestPasswordReset,
  type BetaUser
} from "@/lib/auth";
import { BrandWatermark } from "@/components/brand/BrandWatermark";
import { LanguageToggle } from "@/components/layout/LanguageToggle";
import { PRODUCT_NAME, SUPPORT_EMAIL, SUPPORT_MAILTO } from "@/lib/brand";
import { useI18n } from "@/lib/i18n";

export function LoginForm() {
  const router = useRouter();
  const search = useSearchParams();
  const { t } = useI18n();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [resetMode, setResetMode] = useState<"login" | "request" | "confirm">("login");
  const [resetIdentifier, setResetIdentifier] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sessionMessage, setSessionMessage] = useState<string | null>(null);
  const [validUser, setValidUser] = useState<BetaUser | null>(null);
  const submitLabel = loading
    ? resetMode === "login"
      ? t("auth.loggingIn")
      : "Procesando..."
    : resetMode === "request"
      ? "Enviar instrucciones"
      : resetMode === "confirm"
        ? "Cambiar contrasena"
        : t("auth.loginButton");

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

  useEffect(() => {
    const token = search.get("reset_token");
    if (token) {
      setResetToken(token);
      setResetMode("confirm");
    }
  }, [search]);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    setSessionMessage(null);
    try {
      await loginBeta(identifier, password);
      router.replace(search.get("next") || search.get("redirect") || "/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo iniciar sesion.");
    } finally {
      setLoading(false);
    }
  }

  async function onResetRequest(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    setSessionMessage(null);
    try {
      const payload = await requestPasswordReset(resetIdentifier || identifier);
      setSessionMessage(`${payload.message} El codigo expira en ${payload.expires_minutes} minutos.`);
      setResetMode("confirm");
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo solicitar la recuperacion.");
    } finally {
      setLoading(false);
    }
  }

  async function onResetConfirm(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    setSessionMessage(null);
    try {
      const payload = await confirmPasswordReset(resetToken, newPassword);
      setSessionMessage(payload.message);
      setPassword("");
      setNewPassword("");
      setResetToken("");
      setResetMode("login");
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo actualizar la contrasena.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form
      onSubmit={resetMode === "request" ? onResetRequest : resetMode === "confirm" ? onResetConfirm : onSubmit}
      className="w-full max-w-md rounded-lg border border-line bg-command-850 p-7 shadow-glass backdrop-blur-2xl"
    >
      <div className="mb-6 flex items-start justify-between gap-4">
        <div className="grid h-14 w-14 place-items-center rounded-lg bg-blue-600 text-white shadow-glow">
          {resetMode === "login" ? <Lock className="h-6 w-6" /> : <KeyRound className="h-6 w-6" />}
        </div>
        <LanguageToggle compact />
      </div>
      <p className="text-xs font-bold uppercase text-blue-700">{t("auth.loginKicker")}</p>
      <h1 className="mt-2 text-3xl font-black text-[rgb(var(--ink))]">{PRODUCT_NAME}</h1>
      <p className="mt-3 text-sm leading-6 text-[rgb(var(--muted))]">
        {resetMode === "login"
          ? t("auth.loginHelp")
          : resetMode === "request"
            ? "Ingresa tu usuario o correo. Si existe una cuenta, enviaremos instrucciones seguras para restablecerla."
            : "Pega el codigo recibido y define una nueva contrasena de al menos 8 caracteres."}
      </p>
      <div className="mt-3 flex items-center gap-2 rounded-lg border border-blue-500/20 bg-blue-50 px-3 py-2 text-xs leading-5 text-blue-700">
        {loading ? (
          <LoaderCircle className="h-3.5 w-3.5 shrink-0 animate-spin text-blue-700" aria-hidden="true" />
        ) : (
          <span className="h-2 w-2 shrink-0 rounded-full bg-pitch-500 shadow-[0_0_12px_rgba(22,163,74,0.35)]" aria-hidden="true" />
        )}
        <span>{loading ? t("auth.serverWaking") : t("auth.serverWakeHint")}</span>
      </div>
      <div className="mt-4">
        <BrandWatermark variant="badge" />
      </div>
      {validUser ? (
        <button
          type="button"
          onClick={() => router.push("/dashboard")}
          className="mt-5 flex w-full items-center justify-between rounded-lg border border-blue-500/20 bg-blue-50 px-4 py-3 text-sm font-bold text-blue-700 transition hover:bg-blue-100"
        >
          <span>{t("auth.continueDashboard")}</span>
          <ArrowRight className="h-4 w-4" />
        </button>
      ) : null}
      {resetMode === "login" ? (
        <div className="mt-6 space-y-4">
          <label className="space-y-2">
            <span className="text-xs font-bold uppercase text-[rgb(var(--muted))]">{t("auth.user")}</span>
            <Input
              value={identifier}
              onChange={(event) => setIdentifier(event.target.value)}
              autoComplete="username email"
              placeholder="tu_usuario o correo@dominio.com"
              disabled={loading}
            />
          </label>
          <label className="space-y-2">
            <span className="text-xs font-bold uppercase text-[rgb(var(--muted))]">{t("auth.password")}</span>
            <Input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" disabled={loading} />
          </label>
        </div>
      ) : null}
      {resetMode === "request" ? (
        <div className="mt-6 space-y-4">
          <label className="space-y-2">
            <span className="text-xs font-bold uppercase text-[rgb(var(--muted))]">Usuario o correo</span>
            <Input
              value={resetIdentifier}
              onChange={(event) => setResetIdentifier(event.target.value)}
              autoComplete="email"
              placeholder="tu_usuario o correo@dominio.com"
              disabled={loading}
            />
          </label>
        </div>
      ) : null}
      {resetMode === "confirm" ? (
        <div className="mt-6 space-y-4">
          <label className="space-y-2">
            <span className="text-xs font-bold uppercase text-[rgb(var(--muted))]">Codigo de recuperacion</span>
            <Input value={resetToken} onChange={(event) => setResetToken(event.target.value)} autoComplete="one-time-code" disabled={loading} />
          </label>
          <label className="space-y-2">
            <span className="text-xs font-bold uppercase text-[rgb(var(--muted))]">Nueva contrasena</span>
            <Input type="password" value={newPassword} onChange={(event) => setNewPassword(event.target.value)} autoComplete="new-password" disabled={loading} />
          </label>
        </div>
      ) : null}
      {error ? (
        <div className="mt-4">
          <Alert title="No se pudo iniciar sesion" kind="error">{error}</Alert>
        </div>
      ) : null}
      <Button className="mt-6 w-full" disabled={loading}>
        {loading ? <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
        {submitLabel}
      </Button>
      <div className="mt-4 grid gap-2 sm:grid-cols-2">
        <button
          type="button"
          onClick={() => {
            setError(null);
            setSessionMessage(null);
            setResetMode(resetMode === "login" ? "request" : "login");
          }}
          className="inline-flex min-h-10 items-center justify-center gap-2 rounded-lg border border-line bg-command-850 px-4 py-2 text-sm font-semibold text-[rgb(var(--ink))] transition hover:border-blue-500/30"
        >
          <Mail className="h-4 w-4" />
          {resetMode === "login" ? "Olvide mi contrasena" : "Volver al login"}
        </button>
        {resetMode !== "confirm" ? (
          <button
            type="button"
            onClick={() => {
              setError(null);
              setSessionMessage(null);
              setResetMode("confirm");
            }}
            className="inline-flex min-h-10 items-center justify-center gap-2 rounded-lg border border-line bg-command-850 px-4 py-2 text-sm font-semibold text-[rgb(var(--ink))] transition hover:border-blue-500/30"
          >
            <KeyRound className="h-4 w-4" />
            Ya tengo codigo
          </button>
        ) : null}
      </div>
      <button
        type="button"
        onClick={() => {
          clearSession();
          setValidUser(null);
          setSessionMessage(t("auth.sessionCleared"));
        }}
        className="mt-3 w-full rounded-lg border border-line bg-command-850 px-4 py-2 text-sm font-semibold text-[rgb(var(--ink))] transition hover:border-blue-500/30"
      >
        {t("auth.clearSession")}
      </button>
      {sessionMessage ? <p className="mt-3 text-center text-xs text-blue-700">{sessionMessage}</p> : null}
      <p className="mt-4 text-center text-xs leading-5 text-[rgb(var(--muted))]">
        Soporte:{" "}
        <a className="font-bold text-blue-700 hover:text-blue-900" href={SUPPORT_MAILTO}>
          {SUPPORT_EMAIL}
        </a>
      </p>
    </form>
  );
}
