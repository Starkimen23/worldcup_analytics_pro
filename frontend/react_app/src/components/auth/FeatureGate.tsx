"use client";

import type { FeatureKey } from "@/lib/plans";

/**
 * Public portfolio feature gate.
 * Commercial paywalls have been removed so recruiters and visitors can test
 * every interactive ML model, simulator, and analytics dashboard freely.
 */
export function FeatureGate({
  children
}: {
  feature?: FeatureKey;
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
