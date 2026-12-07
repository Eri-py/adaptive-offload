import {
  appendSample,
  EMPTY_HISTORY,
  estimateOffloadLatency,
  MAX_SAMPLES,
  OFFLOAD_FRESH_MS,
  type LatencySample,
  type SampleHistory,
} from '../../services/networkEstimate';
import type { RoundTripModel } from '../../services/roundTripModel';

const model: RoundTripModel = {
  fittedAt: 'fit-1',
  interceptMs: 20,
  pingCoef: 1,
  uploadKbCoef: 0.5,
  idleSCoef: 2,
  fitScans: 10,
  testScans: 5,
};
const sample = (
  kind: LatencySample['kind'],
  latencyMs: number,
  takenAtMs: number,
): LatencySample => ({
  kind,
  latencyMs,
  takenAtMs,
});
const build = (samples: LatencySample[]): SampleHistory =>
  samples.reduce(appendSample, EMPTY_HISTORY);
const estimate = (history: SampleHistory, nowMs: number, m: RoundTripModel | null = null) =>
  estimateOffloadLatency(history, nowMs, 10000, 100, {
    payloadBytes: 100_000,
    lastRequestAtMs: nowMs - 4000,
    model: m,
  });

describe('estimateOffloadLatency', () => {
  it('is null with no samples', () => {
    const e = estimate(EMPTY_HISTORY, 1000);
    expect(e).toMatchObject({
      predictedOffloadMs: null,
      ageMs: null,
      stale: true,
      pingMs: null,
      estimator: 'fallback',
      estimatorModelId: null,
    });
  });

  it('uses the model with the latest probe as ping', () => {
    const e = estimate(build([sample('probe', 30, 100), sample('probe', 50, 200)]), 1000, model);
    // 20 + 1*50 + 0.5*100 + 2*4
    expect(e.predictedOffloadMs).toBeCloseTo(128);
    expect(e).toMatchObject({
      estimator: 'model',
      estimatorModelId: 'fit-1',
      pingMs: 50,
      idleMs: 4000,
    });
  });

  it('falls back when a model exists but no probe has landed', () => {
    const e = estimate(build([sample('offload', 200, 100)]), 1000, model);
    expect(e.estimator).toBe('fallback');
    expect(e.estimatorModelId).toBeNull();
    expect(e.predictedOffloadMs).toBe(200);
  });

  it('falls back to probe mean plus allowance without offloads', () => {
    const e = estimate(build([sample('probe', 30, 100), sample('probe', 50, 200)]), 1000);
    expect(e.predictedOffloadMs).toBe(140);
  });

  it('averages only fresh offloads', () => {
    const history = build([sample('offload', 500, 0), sample('offload', 200, 70000)]);
    expect(estimate(history, 70000 + 10).predictedOffloadMs).toBe(200);
  });

  it('ignores stale offloads and uses probes', () => {
    const history = build([sample('offload', 500, 0), sample('probe', 40, OFFLOAD_FRESH_MS + 10)]);
    expect(estimate(history, OFFLOAD_FRESH_MS + 20).predictedOffloadMs).toBe(140);
  });

  it('keeps idleMs null before any request', () => {
    const e = estimateOffloadLatency(EMPTY_HISTORY, 1000, 10000, 100, {
      payloadBytes: 1,
      lastRequestAtMs: null,
      model: null,
    });
    expect(e.idleMs).toBeNull();
  });
});

describe('appendSample', () => {
  it('lets probes never evict a fresh offload', () => {
    const probes = Array.from({ length: MAX_SAMPLES * 3 }, (_, i) => sample('probe', 30, 100 + i));
    const history = build([sample('offload', 220, 50), ...probes]);
    expect(history.offloads).toHaveLength(1);
    expect(history.probes).toHaveLength(MAX_SAMPLES);
    expect(estimate(history, 1000).predictedOffloadMs).toBe(220);
  });
});
