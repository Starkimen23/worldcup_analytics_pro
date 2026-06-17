"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { MessageSquare, X } from "lucide-react";
import { submitFeedback } from "@/lib/api";
import { Button } from "@/components/ui/Button";
import { Input, Select } from "@/components/ui/Input";

type FeedbackType =
  | "visual_error"
  | "strange_model_result"
  | "mobile_issue"
  | "hard_to_read_chart"
  | "content_suggestion"
  | "other";

const feedbackTypes: { value: FeedbackType; label: string }[] = [
  { value: "visual_error", label: "Error visual" },
  { value: "strange_model_result", label: "Resultado extrano del modelo" },
  { value: "mobile_issue", label: "Problema en celular" },
  { value: "hard_to_read_chart", label: "Grafica dificil de leer" },
  { value: "content_suggestion", label: "Sugerencia de contenido" },
  { value: "other", label: "Otro" }
];

export function FeedbackButton() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [type, setType] = useState<FeedbackType>("content_suggestion");
  const [device, setDevice] = useState<"Desktop" | "Celular" | "Tablet">("Desktop");
  const [severity, setSeverity] = useState<"Baja" | "Media" | "Alta">("Media");
  const [message, setMessage] = useState("");
  const [rating, setRating] = useState(5);
  const [status, setStatus] = useState<string | null>(null);

  useEffect(() => {
    const openFeedback = () => setOpen(true);
    window.addEventListener("wc2026:open-feedback", openFeedback);
    return () => window.removeEventListener("wc2026:open-feedback", openFeedback);
  }, []);

  async function send() {
    setStatus(null);
    await submitFeedback({ page: pathname, type, message, rating, device, severity });
    setMessage("");
    setStatus("Gracias. Tu comentario fue registrado.");
  }

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        className="fixed bottom-5 right-5 z-50 hidden items-center gap-2 rounded-full border border-cyan-300/30 bg-cyan-400/15 px-4 py-3 text-sm font-bold text-cyan-100 shadow-glow backdrop-blur-xl transition hover:bg-cyan-400/25 sm:inline-flex"
        aria-label="Enviar sugerencia"
        title="Enviar sugerencia"
      >
        <MessageSquare className="h-4 w-4" />
        <span className="sr-only sm:not-sr-only">Enviar sugerencia</span>
      </button>
      {open ? (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/60 p-4 backdrop-blur-sm">
          <div className="max-h-[calc(100dvh-2rem)] w-full max-w-lg overflow-y-auto rounded-3xl border border-line bg-command-950 p-6 shadow-glow" role="dialog" aria-modal="true" aria-labelledby="feedback-title">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs font-bold uppercase tracking-[0.18em] text-cyan-200">Feedback de producto</p>
                <h3 id="feedback-title" className="mt-1 text-xl font-black text-white">Enviar sugerencia</h3>
              </div>
              <button onClick={() => setOpen(false)} className="rounded-xl p-2 text-slate-400 hover:bg-white/10 hover:text-white" aria-label="Cerrar formulario de sugerencias">
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="mt-5 space-y-4">
              <label className="space-y-2">
                <span className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">Tipo</span>
                <Select value={type} onChange={(event) => setType(event.target.value as FeedbackType)}>
                  {feedbackTypes.map((item) => (
                    <option key={item.value} value={item.value}>
                      {item.label}
                    </option>
                  ))}
                </Select>
              </label>
              <div className="grid gap-4 md:grid-cols-2">
                <label className="space-y-2">
                  <span className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">Dispositivo</span>
                  <Select value={device} onChange={(event) => setDevice(event.target.value as typeof device)}>
                    <option value="Desktop">Desktop</option>
                    <option value="Celular">Celular</option>
                    <option value="Tablet">Tablet</option>
                  </Select>
                </label>
                <label className="space-y-2">
                  <span className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">Severidad</span>
                  <Select value={severity} onChange={(event) => setSeverity(event.target.value as typeof severity)}>
                    <option value="Baja">Baja</option>
                    <option value="Media">Media</option>
                    <option value="Alta">Alta</option>
                  </Select>
                </label>
              </div>
              <div className="rounded-xl border border-line bg-white/[0.04] p-3 text-xs text-slate-400">
                Pagina actual: <span className="text-slate-200">{pathname}</span>
              </div>
              <label className="space-y-2">
                <span className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">Mensaje</span>
                <textarea
                  value={message}
                  onChange={(event) => setMessage(event.target.value)}
                  className="min-h-32 w-full rounded-xl border border-line bg-command-950/70 px-3 py-2 text-sm text-white outline-none transition placeholder:text-slate-500 focus:border-cyan-400 focus:ring-2 focus:ring-cyan-400/20"
                />
              </label>
              <label className="space-y-2">
                <span className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">Rating</span>
                <Input type="number" min={1} max={5} value={rating} onChange={(event) => setRating(Number(event.target.value))} />
              </label>
            </div>
            {status ? <p className="mt-4 rounded-xl border border-pitch-500/30 bg-pitch-500/10 p-3 text-sm text-pitch-500">{status}</p> : null}
            <div className="mt-5 flex justify-end gap-3">
              <Button variant="ghost" onClick={() => setOpen(false)}>Cerrar</Button>
              <Button onClick={send} disabled={message.trim().length < 3}>Enviar</Button>
            </div>
          </div>
        </div>
      ) : null}
    </>
  );
}
