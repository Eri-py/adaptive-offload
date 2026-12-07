export type CascadeAction = 'answer' | 'escalate' | 'keep';
export type CascadeReason = 'confident' | 'fits' | 'no_budget' | 'over_budget' | 'no_estimate';

export type CascadeInput = {
  imageScore: number;
  threshold: number;
  // null means no budget: any unsure scan escalates.
  budgetMs: number | null;
  // Decode + model + postprocess time already spent on the phone.
  phoneMs: number;
  // null means no usable network estimate.
  predictedRoundTripMs: number | null;
};

export type CascadeDecision = {
  action: CascadeAction;
  reason: CascadeReason;
  remainingBudgetMs: number | null;
};

export function decideCascade(input: CascadeInput): CascadeDecision {
  const { imageScore, threshold, budgetMs, phoneMs, predictedRoundTripMs } = input;
  // Computed for every case so the scan record always carries it.
  const remainingBudgetMs = budgetMs === null ? null : budgetMs - phoneMs;

  if (imageScore >= threshold) return { action: 'answer', reason: 'confident', remainingBudgetMs };
  if (remainingBudgetMs === null) return { action: 'escalate', reason: 'no_budget', remainingBudgetMs };
  if (predictedRoundTripMs === null) return { action: 'keep', reason: 'no_estimate', remainingBudgetMs };
  // A negative remainder never fits because predicted times are non-negative.
  if (predictedRoundTripMs <= remainingBudgetMs) return { action: 'escalate', reason: 'fits', remainingBudgetMs };
  return { action: 'keep', reason: 'over_budget', remainingBudgetMs };
}
