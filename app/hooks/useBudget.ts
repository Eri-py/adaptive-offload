import { useCallback, useEffect, useState } from 'react';
import { DEFAULT_BUDGET_MS, readBudget, writeBudget } from '../services/budgetSetting';
import type { Budget } from '../services/budgetSetting';

export type UseBudget = {
  budgetMs: Budget;
  // False until the saved value has been read; scans before that use the default.
  loaded: boolean;
  setBudget: (budgetMs: Budget) => Promise<void>;
  // Why the last save failed, or null.
  saveError: string | null;
};

export function useBudget(): UseBudget {
  const [budgetMs, setBudgetMs] = useState<Budget>(DEFAULT_BUDGET_MS);
  const [loaded, setLoaded] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    readBudget()
      .then((value) => {
        if (active) setBudgetMs(value);
      })
      .catch((error: unknown) => {
        console.warn('Budget read failed, using default', error);
      })
      .finally(() => {
        if (active) setLoaded(true);
      });
    return () => {
      active = false;
    };
  }, []);

  const setBudget = useCallback(async (next: Budget): Promise<void> => {
    // The choice applies now even if saving it fails.
    setBudgetMs(next);
    try {
      await writeBudget(next);
      setSaveError(null);
    } catch (error) {
      setSaveError(error instanceof Error ? error.message : String(error));
    }
  }, []);

  return { budgetMs, loaded, setBudget, saveError };
}
