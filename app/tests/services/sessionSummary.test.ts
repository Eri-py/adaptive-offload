import { serverGflops } from '../../services/detectionConfig';
import type { ScanOutcome, ServerRun } from '../../services/detectionScanRecord';
import { median, summarize } from '../../services/sessionSummary';

const phone = {
  prepareMs: 5,
  decodeMs: 10,
  modelMs: 60,
  postprocessMs: 10,
  detections: [],
  score: 0.5,
  found: 1,
};

const base: ScanOutcome = {
  photoSource: 'sample',
  sampleImageId: 1,
  imageWidth: 640,
  imageHeight: 480,
  payloadBytes: 1000,
  imageScore: 0.5,
  threshold: 0.8,
  budgetMs: 500,
  predictedRoundTripMs: 200,
  estimateAgeMs: 0,
  estimateSamples: 3,
  estimateOffloadSamples: 2,
  estimateProbeSamples: 1,
  probeAllowanceMs: 50,
  pingMs: null,
  idleMs: null,
  estimator: 'fallback',
  estimatorModelId: null,
  cascade: { action: 'answer', reason: 'confident', remainingBudgetMs: 400 },
  path: 'phone',
  reason: 'confident',
  escalationFailure: null,
  phone,
  server: null,
  otherPathFailure: null,
  known: 3,
  totalWaitMs: 90,
  budgetMet: true,
};

function serverRun(over: Partial<ServerRun>): ServerRun {
  return {
    role: 'escalation',
    roundTripMs: 300,
    computeMs: 100,
    requestId: 'r',
    detections: [],
    score: 0.9,
    found: 3,
    ...over,
  };
}

const phoneAnswer = (over: Partial<ScanOutcome> = {}): ScanOutcome => ({ ...base, ...over });
const serverAnswer = (computeMs: number, found = 3): ScanOutcome => ({
  ...base,
  path: 'server',
  reason: 'fits',
  server: serverRun({ computeMs, found }),
});
const failed: ScanOutcome = {
  ...base,
  path: 'phone_kept',
  reason: 'server_failed',
  escalationFailure: { kind: 'timeout', message: 'timed out' },
};
const kept = (over: Partial<ScanOutcome> = {}): ScanOutcome => ({
  ...base,
  path: 'phone_kept',
  reason: 'over_budget',
  predictedRoundTripMs: 700,
  ...over,
});

describe('median', () => {
  it('handles odd, even and empty lists', () => {
    expect(median([3, 1, 2])).toBe(2);
    expect(median([4, 1, 3, 2])).toBe(2.5);
    expect(median([])).toBeNull();
  });
});

describe('summarize', () => {
  const mixed = [
    phoneAnswer(),
    phoneAnswer({ predictedRoundTripMs: null }),
    kept(),
    kept({ known: 3, server: serverRun({ role: 'other_path', computeMs: 300, found: 3 }) }),
    serverAnswer(100),
    failed,
  ];

  it('counts and splits agree with the inputs', () => {
    const s = summarize(mixed);
    expect(s.scanCount).toBe(6);
    expect(s.split).toEqual({ phone: 2, server: 1, kept: 3 });
    expect(s.phoneShare).toBeCloseTo(2 / 6);
    expect(s.serverCallsAvoided).toBe(4);
    expect(s.photosNotUploaded).toBe(4);
    expect(s.gflopsAvoided).toBeCloseTo(4 * serverGflops);
    expect(s.roundTripsSkippedMs).toBe(200 + 700 + 700);
    expect(s.phoneTimeDiscardedMs).toBe(80);
  });

  it('multiplies avoided calls by the median measured compute', () => {
    // Computes measured: 300 (other path) and 100 (escalation) -> median 200.
    expect(summarize(mixed).serverComputeSavedMs).toBe(4 * 200);
  });

  it('reports not yet measured when no server run exists', () => {
    const s = summarize([phoneAnswer(), failed]);
    expect(s.serverComputeSavedMs).toBeNull();
    expect(s.serverCallsAvoided).toBe(1);
  });

  it('uses the middle compute for an odd count', () => {
    const s = summarize([phoneAnswer(), serverAnswer(50), serverAnswer(400), serverAnswer(100)]);
    expect(s.serverComputeSavedMs).toBe(1 * 100);
  });

  it('counts objects missed against the server on samples where both ran', () => {
    const s = summarize([
      // Kept phone found 1 of 3, server found 3: 2 missed.
      kept({ server: serverRun({ role: 'other_path', found: 3 }) }),
      // Server answered: the shown answer is the server's, nothing missed.
      serverAnswer(100, 3),
      // Phone found more than the server: clamped at zero.
      kept({ phone: { ...phone, found: 3 }, server: serverRun({ role: 'other_path', found: 2 }) }),
      // No server run, and a camera photo: neither counts.
      phoneAnswer(),
      kept({ known: null, phone: { ...phone, found: null }, server: serverRun({ found: null }) }),
    ]);
    expect(s.missed).toEqual({ objects: 2, known: 9, samples: 3 });
  });

  it('handles an empty session', () => {
    const s = summarize([]);
    expect(s.scanCount).toBe(0);
    expect(s.phoneShare).toBe(0);
    expect(s.serverComputeSavedMs).toBeNull();
  });
});
