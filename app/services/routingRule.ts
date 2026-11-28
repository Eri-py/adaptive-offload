// Pure: no React, no I/O. Deterministic: same inputs always give the same decision.

export type RoutePath = 'local' | 'offload';

export type RouteReason =
  | 'no_estimate' // nothing to compare, so an offload cannot be shown to fit
  | 'no_budget' // every offload fits by definition
  | 'fits'
  | 'exceeds';

export type RouteDecision = {
  path: RoutePath;
  reason: RouteReason;
  // Echoed so the UI and the record show exactly what was compared.
  budgetMs: number | null;
  predictedOffloadMs: number | null;
};

export function decideRoute(
  budgetMs: number | null,
  predictedOffloadMs: number | null,
): RouteDecision {
  const base = { budgetMs, predictedOffloadMs };
  // Checked first: with no budget nothing can fail to fit, so no_estimate (which only stops
  // a claimed fit we cannot show) does not apply. A failed offload falls back to local anyway.
  if (budgetMs === null) return { ...base, path: 'offload', reason: 'no_budget' };
  if (predictedOffloadMs === null) return { ...base, path: 'local', reason: 'no_estimate' };
  // Local even if it too will miss the budget: not fitting is no reason to refuse to answer.
  return predictedOffloadMs <= budgetMs
    ? { ...base, path: 'offload', reason: 'fits' }
    : { ...base, path: 'local', reason: 'exceeds' };
}
