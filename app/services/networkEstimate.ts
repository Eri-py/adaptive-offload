// Pure: no React, no I/O. Times come from performance.now() (monotonic, fractional).
import { predictRoundTrip, type RoundTripModel } from './roundTripModel';

export const MAX_SAMPLES = 5;

// An offload older than this no longer describes the network; the estimate falls back to probes.
export const OFFLOAD_FRESH_MS = 60000;

// An offload sample is a full round trip; a probe sample is only the health check.
export type LatencySample = {
  kind: 'offload' | 'probe';
  latencyMs: number;
  // performance.now() at the moment the sample was taken.
  takenAtMs: number;
};

// Kept apart so a burst of probes can never evict the offloads that describe a full round trip.
export type SampleHistory = {
  probes: readonly LatencySample[];
  offloads: readonly LatencySample[];
};

export const EMPTY_HISTORY: SampleHistory = { probes: [], offloads: [] };

export type EstimateInputs = {
  // Bytes the upload will carry.
  payloadBytes: number;
  // performance.now() of the latest dispatched request; null before any.
  lastRequestAtMs: number | null;
  // A valid fitted model, or null to use the fallback.
  model: RoundTripModel | null;
};

export type NetworkEstimate = {
  // Null when there is nothing to predict from.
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
  // Latest probe round trip; null when no probe has landed.
  pingMs: number | null;
  // Time since the latest request of any kind; null when none has been sent.
  idleMs: number | null;
  estimator: 'model' | 'fallback';
  // The model's fitted_at when estimator is 'model', else null.
  estimatorModelId: string | null;
};

export function appendSample(history: SampleHistory, sample: LatencySample): SampleHistory {
  if (sample.kind === 'probe') {
    return { ...history, probes: [...history.probes, sample].slice(-MAX_SAMPLES) };
  }
  return { ...history, offloads: [...history.offloads, sample].slice(-MAX_SAMPLES) };
}

function mean(values: readonly number[]): number {
  return values.reduce((sum, v) => sum + v, 0) / values.length;
}

function fallbackMs(
  history: SampleHistory,
  nowMs: number,
  probeAllowanceMs: number,
): number | null {
  const fresh = history.offloads.filter((s) => nowMs - s.takenAtMs < OFFLOAD_FRESH_MS);
  if (fresh.length > 0) return mean(fresh.map((s) => s.latencyMs));
  if (history.probes.length > 0)
    return mean(history.probes.map((s) => s.latencyMs)) + probeAllowanceMs;
  return null;
}

export function estimateOffloadLatency(
  history: SampleHistory,
  nowMs: number,
  probeIntervalMs: number,
  probeAllowanceMs: number,
  inputs: EstimateInputs,
): NetworkEstimate {
  const probes = history.probes.slice(-MAX_SAMPLES);
  const offloads = history.offloads.slice(-MAX_SAMPLES);
  const all = [...probes, ...offloads];
  const newestAt = all.reduce((max, s) => Math.max(max, s.takenAtMs), -Infinity);
  const ageMs = all.length === 0 ? null : Math.max(0, nowMs - newestAt);
  const idleMs =
    inputs.lastRequestAtMs === null ? null : Math.max(0, nowMs - inputs.lastRequestAtMs);
  const pingMs = probes.length === 0 ? null : probes[probes.length - 1].latencyMs;

  // The fitted model needs a ping to predict from; without one the fallback answers.
  const model = pingMs !== null ? inputs.model : null;
  const predictedOffloadMs =
    model !== null && pingMs !== null
      ? predictRoundTrip(model, {
          pingMs,
          uploadBytes: inputs.payloadBytes,
          idleMs: idleMs ?? 0,
        })
      : fallbackMs({ probes, offloads }, nowMs, probeAllowanceMs);

  return {
    predictedOffloadMs,
    sampleCount: all.length,
    offloadSamples: offloads.length,
    probeSamples: probes.length,
    probeAllowanceMs,
    ageMs,
    stale: ageMs === null || ageMs > probeIntervalMs,
    pingMs,
    idleMs,
    estimator: model !== null ? 'model' : 'fallback',
    estimatorModelId: model !== null ? model.fittedAt : null,
  };
}
