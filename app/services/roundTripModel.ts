// Pure: no React, no I/O. The fitted model is a plain linear formula over three measured inputs.

export type RoundTripModel = {
  fittedAt: string;
  interceptMs: number;
  pingCoef: number;
  uploadKbCoef: number;
  idleSCoef: number;
  fitScans: number;
  testScans: number;
};

export type RoundTripInputs = {
  pingMs: number;
  uploadBytes: number;
  idleMs: number;
};

export type ParsedModel = { model: RoundTripModel | null; reason: string | null };

const NUMBER_FIELDS = [
  'intercept_ms',
  'ping_ms',
  'upload_kb',
  'idle_s',
  'fit_scans',
  'test_scans',
] as const;

function invalid(reason: string): ParsedModel {
  return { model: null, reason };
}

// A null model or any malformed field yields no model and a reason; it never throws.
export function parseRoundTripModel(json: unknown): ParsedModel {
  const root = json as { version?: unknown; model?: unknown } | null;
  if (root === null || typeof root !== 'object') return invalid('Model file is not an object');
  if (root.version !== 1) return invalid('Unsupported model file version');
  if (root.model === null || root.model === undefined) return invalid('No model fitted yet');
  const raw = root.model as Record<string, unknown>;
  if (typeof raw !== 'object') return invalid('Model entry is not an object');
  if (typeof raw.fitted_at !== 'string' || raw.fitted_at === '') {
    return invalid('Model is missing fitted_at');
  }
  const values: Record<string, number> = {};
  for (const field of NUMBER_FIELDS) {
    const value = raw[field];
    if (typeof value !== 'number' || !Number.isFinite(value)) {
      return invalid(`Model field ${field} is missing or not a finite number`);
    }
    values[field] = value;
  }
  return {
    model: {
      fittedAt: raw.fitted_at,
      interceptMs: values.intercept_ms,
      pingCoef: values.ping_ms,
      uploadKbCoef: values.upload_kb,
      idleSCoef: values.idle_s,
      fitScans: values.fit_scans,
      testScans: values.test_scans,
    },
    reason: null,
  };
}

// Never below the ping: a full round trip cannot be faster than the health check alone.
export function predictRoundTrip(model: RoundTripModel, inputs: RoundTripInputs): number {
  const predicted =
    model.interceptMs +
    model.pingCoef * inputs.pingMs +
    model.uploadKbCoef * (inputs.uploadBytes / 1000) +
    model.idleSCoef * (inputs.idleMs / 1000);
  return Math.max(predicted, inputs.pingMs);
}
