export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000"
).replace(/\/$/, "");

export const API_HEALTH_URL = `${API_BASE_URL}/health`;

export function logApiDiagnostic(
  context: string,
  details: {
    path?: string;
    url?: string;
    status?: number;
    error?: unknown;
  } = {}
) {
  if (process.env.NODE_ENV === "production") return;
  const error = details.error instanceof Error ? details.error.message : details.error;
  // Development-only diagnostics. No token, password or personal data is logged.
  console.info("[WC2026 API diagnostics]", {
    context,
    apiBaseUrl: API_BASE_URL,
    healthEndpoint: API_HEALTH_URL,
    path: details.path,
    url: details.url,
    status: details.status,
    error
  });
}
