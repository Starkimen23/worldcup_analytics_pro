"use client";

/**
 * Public portfolio access guard.
 * All Data Science case-study dashboards, simulators, and methodology pages
 * are open to recruiters and visitors without login or paywalls.
 */
export function AuthGuard({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
