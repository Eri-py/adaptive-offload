// Pure: no React, no I/O. Times come from performance.now() (monotonic, fractional).

export const MAX_SAMPLES = 5;

// An offload sample is a full round trip; a probe sample is only the health check.
export type LatencySample = {
  kind: 'offload' | 'probe';
  latencyMs: number;
  // performance.now() at the moment the sample was taken.
  takenAtMs: number;
};

export type NetworkEstimate = {
  // Null when there are no samples.
  predictedOffloadMs: number | null;
  sampleCount: number;
  // sampleCount split by kind: probe samples lean on probeAllowanceMs rather than a round trip.
  offloadSamples: number;
  probeSamples: number;
  // The constant added to each probe sample; carried so a record can attribute the estimate.
  probeAllowanceMs: number;
  // Age of the newest sample at nowMs; null when there are no samples.
  ageMs: number | null;
  // True when there are no samples or the newest is older than one probe interval.
  stale: boolean;
};

export function appendSample(
  history: readonly LatencySample[],
  sample: LatencySample,
): LatencySample[] {
  return [...history, sample].slice(-MAX_SAMPLES);
}

export function estimateOffloadLatency(
  history: readonly LatencySample[],
  nowMs: number,
  probeIntervalMs: number,
  probeAllowanceMs: number,
): NetworkEstimate {
  const recent = history.slice(-MAX_SAMPLES);
  if (recent.length === 0) {
    return {
      predictedOffloadMs: null,
      sampleCount: 0,
      offloadSamples: 0,
      probeSamples: 0,
      probeAllowanceMs,
      ageMs: null,
      stale: true,
    };
  }
  const total = recent.reduce(
    (sum, s) => sum + (s.kind === 'probe' ? s.latencyMs + probeAllowanceMs : s.latencyMs),
    0,
  );
  const offloadSamples = recent.filter((s) => s.kind === 'offload').length;
  const newest = recent[recent.length - 1];
  const ageMs = Math.max(0, nowMs - newest.takenAtMs);
  return {
    predictedOffloadMs: total / recent.length,
    sampleCount: recent.length,
    offloadSamples,
    probeSamples: recent.length - offloadSamples,
    probeAllowanceMs,
    ageMs,
    stale: ageMs > probeIntervalMs,
  };
}
