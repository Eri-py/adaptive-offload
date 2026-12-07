import { File, Paths } from 'expo-file-system';
import { BUDGET_PRESETS } from './routerConfig';

export const DEFAULT_BUDGET_MS = 200;

// null means "none": every offload fits.
export type Budget = number | null;

function budgetFile(): File {
  return new File(Paths.document, 'budget.json');
}

export function isValidBudget(value: unknown): value is Budget {
  return BUDGET_PRESETS.some((preset) => preset.budgetMs === value);
}

export async function readBudget(): Promise<Budget> {
  try {
    const file = budgetFile();
    if (!file.exists) return DEFAULT_BUDGET_MS;
    const parsed = JSON.parse(await file.text()) as { budgetMs?: unknown } | null;
    // JSON null round-trips, but a missing key must fall back rather than read as "none".
    if (parsed != null && 'budgetMs' in parsed && isValidBudget(parsed.budgetMs)) {
      return parsed.budgetMs;
    }
  } catch (error) {
    console.warn('Budget setting unreadable, using default', error);
  }
  return DEFAULT_BUDGET_MS;
}

export async function writeBudget(budgetMs: Budget): Promise<void> {
  if (!isValidBudget(budgetMs)) {
    throw new Error(`Budget must be one of the presets: ${String(budgetMs)}`);
  }
  try {
    const file = budgetFile();
    if (!file.exists) file.create();
    file.write(JSON.stringify({ budgetMs }));
  } catch (error) {
    throw new Error(`Could not save budget: ${String(error)}`);
  }
}
