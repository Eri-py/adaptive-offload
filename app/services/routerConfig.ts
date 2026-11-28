import { File, Paths } from 'expo-file-system';

export const DEFAULT_PROBE_INTERVAL_MS = 10000;

// A probe times only the health check, which skips inference and the image upload. Measured:
// 161 ms for a full offload against 34 ms for the health check, so 161 - 34 = 127 ms is added.
export const DEFAULT_PROBE_ALLOWANCE_MS = 127;

export type RouterConfig = {
  probeIntervalMs: number;
  probeAllowanceMs: number;
};

export type RouterConfigResult = {
  config: RouterConfig;
  // True when the stored file was missing or unreadable, so the caller can tell the user.
  usedDefault: boolean;
};

// A budget of null means "none": every offload fits by definition.
export type BudgetPreset = {
  label: string;
  budgetMs: number | null;
};

export const BUDGET_PRESETS: readonly BudgetPreset[] = [
  { label: '100 ms', budgetMs: 100 },
  { label: '200 ms', budgetMs: 200 },
  { label: '400 ms', budgetMs: 400 },
  { label: 'None', budgetMs: null },
];

const DEFAULT_CONFIG: RouterConfig = {
  probeIntervalMs: DEFAULT_PROBE_INTERVAL_MS,
  probeAllowanceMs: DEFAULT_PROBE_ALLOWANCE_MS,
};

function configFile(): File {
  return new File(Paths.document, 'router-config.json');
}

function isPositiveNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value) && value > 0;
}

export async function readRouterConfig(): Promise<RouterConfigResult> {
  try {
    const file = configFile();
    if (!file.exists) return { config: { ...DEFAULT_CONFIG }, usedDefault: true };
    const parsed = JSON.parse(await file.text()) as {
      probeIntervalMs?: unknown;
      probeAllowanceMs?: unknown;
    } | null;
    if (isPositiveNumber(parsed?.probeIntervalMs) && isPositiveNumber(parsed?.probeAllowanceMs)) {
      return {
        config: {
          probeIntervalMs: parsed.probeIntervalMs,
          probeAllowanceMs: parsed.probeAllowanceMs,
        },
        usedDefault: false,
      };
    }
  } catch (error) {
    console.warn('Router config unreadable, using default', error);
  }
  return { config: { ...DEFAULT_CONFIG }, usedDefault: true };
}

export async function writeRouterConfig(config: RouterConfig): Promise<void> {
  if (!isPositiveNumber(config.probeIntervalMs)) {
    throw new Error(`Probe interval must be a positive number of milliseconds: ${config.probeIntervalMs}`);
  }
  if (!isPositiveNumber(config.probeAllowanceMs)) {
    throw new Error(`Probe allowance must be a positive number of milliseconds: ${config.probeAllowanceMs}`);
  }
  try {
    const file = configFile();
    if (!file.exists) file.create();
    file.write(JSON.stringify(config));
  } catch (error) {
    throw new Error(`Could not save router config: ${String(error)}`);
  }
}
