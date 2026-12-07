import { decideCascade } from '../../services/cascadeRule';

const base = { imageScore: 0.5, threshold: 0.8, budgetMs: 400, phoneMs: 100, predictedRoundTripMs: 200 };

describe('decideCascade', () => {
  it('answers when confident, still reporting the remainder', () => {
    expect(decideCascade({ ...base, imageScore: 0.95 })).toEqual({
      action: 'answer', reason: 'confident', remainingBudgetMs: 300,
    });
  });

  it('answers when the score equals the threshold', () => {
    expect(decideCascade({ ...base, imageScore: 0.8 }).action).toBe('answer');
  });

  it('answers when confident with no budget and reports a null remainder', () => {
    expect(decideCascade({ ...base, imageScore: 0.9, budgetMs: null })).toEqual({
      action: 'answer', reason: 'confident', remainingBudgetMs: null,
    });
  });

  it('escalates when the prediction fits the remainder', () => {
    expect(decideCascade(base)).toEqual({ action: 'escalate', reason: 'fits', remainingBudgetMs: 300 });
  });

  it('escalates when the prediction equals the remainder', () => {
    expect(decideCascade({ ...base, predictedRoundTripMs: 300 }).action).toBe('escalate');
  });

  it('keeps the phone answer when over budget', () => {
    expect(decideCascade({ ...base, predictedRoundTripMs: 301 })).toEqual({
      action: 'keep', reason: 'over_budget', remainingBudgetMs: 300,
    });
  });

  it('keeps the phone answer with no estimate', () => {
    expect(decideCascade({ ...base, predictedRoundTripMs: null })).toEqual({
      action: 'keep', reason: 'no_estimate', remainingBudgetMs: 300,
    });
  });

  it.each([200, null])('escalates with no budget and estimate %s', (predictedRoundTripMs) => {
    expect(decideCascade({ ...base, budgetMs: null, predictedRoundTripMs })).toEqual({
      action: 'escalate', reason: 'no_budget', remainingBudgetMs: null,
    });
  });

  it('never fits a negative remainder', () => {
    expect(decideCascade({ ...base, budgetMs: 100, phoneMs: 150, predictedRoundTripMs: 0 })).toEqual({
      action: 'keep', reason: 'over_budget', remainingBudgetMs: -50,
    });
  });
});
