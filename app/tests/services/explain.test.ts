import { testAccuracyGivenUp } from '../../services/detectionConfig';
import type { ScanOutcome } from '../../services/detectionScanRecord';
import { explain, routeChip, serverComputeMedian } from '../../services/explain';
import type { Explanation, TextSegment } from '../../services/explain';

const phoneRun = {
  prepareMs: 5,
  decodeMs: 10,
  modelMs: 20,
  postprocessMs: 1,
  detections: [],
  score: 0.81,
  found: 3 as number | null,
};

function outcome(overrides: Partial<ScanOutcome> = {}): ScanOutcome {
  return {
    photoSource: 'sample',
    sampleImageId: 7,
    imageWidth: 640,
    imageHeight: 480,
    payloadBytes: 38 * 1024,
    imageScore: 0.81,
    threshold: 0.62,
    budgetMs: 200,
    predictedRoundTripMs: 74,
    estimateAgeMs: 4000,
    estimateSamples: 3,
    estimateOffloadSamples: 1,
    estimateProbeSamples: 2,
    probeAllowanceMs: 127,
    pingMs: null,
    idleMs: null,
    estimator: 'fallback',
    estimatorModelId: null,
    cascade: { action: 'answer', reason: 'confident', remainingBudgetMs: 169 },
    path: 'phone',
    reason: 'confident',
    escalationFailure: null,
    phone: phoneRun,
    server: null,
    otherPathFailure: null,
    known: 3,
    totalWaitMs: 31,
    budgetMet: true,
    ...overrides,
  };
}

const serverRun = (found: number | null, role: 'escalation' | 'other_path' = 'escalation') => ({
  role,
  roundTripMs: 118,
  computeMs: 35,
  requestId: null,
  detections: [],
  score: 0.9,
  found,
});

const escalated = outcome({
  imageScore: 0.41,
  path: 'server',
  reason: 'fits',
  cascade: { action: 'escalate', reason: 'fits', remainingBudgetMs: 169 },
  server: serverRun(5),
  phone: { ...phoneRun, found: 2 },
  known: 5,
  totalWaitMs: 149,
});

const kept = outcome({
  imageScore: 0.41,
  path: 'phone_kept',
  reason: 'over_budget',
  budgetMs: 100,
  predictedRoundTripMs: 148,
  cascade: { action: 'keep', reason: 'over_budget', remainingBudgetMs: 69 },
  photoSource: 'camera',
  sampleImageId: null,
  known: null,
  phone: { ...phoneRun, found: null },
});

const text = (segments: TextSegment[]): string => segments.map((s) => s.text).join('');
const rowsOf = (e: Explanation, title: string) =>
  e.sections.find((s) => s.title === title)?.rows ?? [];

describe('explain', () => {
  it('words a confident phone answer', () => {
    const e = explain(outcome(), null);
    expect(e.tone).toBe('phone');
    expect(e.kicker).toBe('Answered on your phone');
    expect(text(e.sentence)).toBe(
      'Its confidence was 0.81, above the 0.62 bar, so the photo never left the device.',
    );
    expect(e.stages[1]).toMatchObject({ stage: 'server', value: 'not needed', skipped: true });
  });

  it('says the estimate fit the budget left after the phone ran', () => {
    const e = explain(escalated, null);
    expect(e.kicker).toBe('Sent to the server');
    expect(text(e.sentence)).toContain('fit the 169 ms left of your 200 ms budget');
    expect(e.stages.map((s) => s.value)).toEqual(['31 ms', '118 ms', '149 ms']);
    expect(e.stagesFooter).toContain('35 ms was GPU compute');
  });

  it('explains a server call made because there is no budget', () => {
    const e = explain(
      outcome({
        ...escalated,
        budgetMs: null,
        reason: 'no_budget',
        cascade: { action: 'escalate', reason: 'no_budget', remainingBudgetMs: null },
      }),
      null,
    );
    expect(text(e.sentence)).toContain('no budget set');
  });

  it('keeps the phone answer when the estimate exceeds the budget left', () => {
    const e = explain(kept, null);
    expect(e.tone).toBe('kept');
    expect(e.kicker).toBe("Kept the phone's answer");
    expect(text(e.sentence)).toContain('148 ms, was over the 69 ms left of your 100 ms budget');
    expect(e.stages[1]).toMatchObject({ value: '148 > 69 ms', skipped: true });
  });

  it('says the phone used all of the budget when none was left', () => {
    const e = explain(
      outcome({
        ...kept,
        cascade: { action: 'keep', reason: 'over_budget', remainingBudgetMs: 0 },
      }),
      null,
    );
    expect(text(e.sentence)).toContain('could not fit: the phone used all of your 100 ms budget.');
  });

  it('names the missing estimate and the failed call', () => {
    const noEstimate = explain(
      outcome({
        ...kept,
        reason: 'no_estimate',
        predictedRoundTripMs: null,
        cascade: { action: 'keep', reason: 'no_estimate', remainingBudgetMs: 69 },
      }),
      null,
    );
    expect(noEstimate.stages[1].value).toBe('no estimate');
    expect(text(noEstimate.sentence)).toContain('no network estimate');

    const failed = explain(
      outcome({
        ...kept,
        reason: 'server_failed',
        escalationFailure: { kind: 'timeout', message: 'slow' },
        totalWaitMs: 5031,
      }),
      null,
    );
    expect(failed.stages[1].value).toBe('failed: timeout');
    expect(rowsOf(failed, 'What it cost')[0].label).toBe('Waited on the failed call');
  });

  it('shows "Not yet measured" until a server run exists, then the median', () => {
    expect(rowsOf(explain(outcome(), null), 'What it saved')[1].value).toBe('Not yet measured');
    expect(rowsOf(explain(outcome(), 35), 'What it saved')[1]).toMatchObject({
      value: '35 ms',
      source: 'measured',
    });
  });

  it('tags the round trip as a live estimate, or says there is none', () => {
    expect(rowsOf(explain(outcome(), null), 'What it saved')[0]).toMatchObject({
      value: '74 ms',
      source: 'live estimate',
    });
    const none = explain(outcome({ predictedRoundTripMs: null }), null);
    expect(rowsOf(none, 'What it saved')[0].value).toBe('No estimate');
  });

  it('gives the test-set accuracy from detectionConfig on phone answers only', () => {
    const cost = rowsOf(explain(outcome(), null), 'What it cost');
    const expected = `−${(testAccuracyGivenUp.value * 100).toFixed(1)} pts`;
    expect(cost.find((r) => r.source === 'test set')?.value).toBe(expected);
    expect(JSON.stringify(explain(kept, null))).not.toContain('test set');
  });

  it('says "No known answer" for camera and library photos', () => {
    expect(rowsOf(explain(kept, null), 'What it cost')[0]).toMatchObject({
      value: 'No known answer',
      source: 'camera',
    });
    const library = explain(outcome({ photoSource: 'library', known: null }), null);
    expect(rowsOf(library, 'What it cost')[0]).toMatchObject({
      value: 'No known answer',
      source: 'library',
    });
  });

  it('shows found-of-known for both models where both ran', () => {
    const rows = rowsOf(explain(escalated, null), 'What it bought');
    expect(rows.map((r) => [r.label, r.value])).toEqual([
      ['Phone found', '2 of 5 found'],
      ['Server found', '5 of 5 found'],
    ]);
    const both = outcome({ server: serverRun(3, 'other_path') });
    expect(rowsOf(explain(both, null), 'What it cost').slice(0, 2)).toHaveLength(2);
  });

  it('charges the phone time that was discarded on an escalation', () => {
    const cost = rowsOf(explain(escalated, null), 'What it cost');
    expect(cost[0]).toMatchObject({ label: 'Phone ran first, then discarded', value: '+31 ms' });
    expect(cost[2].value).toBe('38 KB');
  });
});

describe('routeChip', () => {
  it('labels each path', () => {
    expect(routeChip(outcome())).toEqual({ tone: 'phone', label: 'On phone · 31 ms' });
    expect(routeChip(escalated)).toEqual({ tone: 'server', label: 'Server · 149 ms' });
    expect(routeChip(kept)).toEqual({ tone: 'kept', label: 'On phone · server too slow' });
  });
});

describe('serverComputeMedian', () => {
  it('is null with no server runs and the median otherwise', () => {
    expect(serverComputeMedian([outcome()])).toBeNull();
    const a = outcome({ server: { ...serverRun(1), computeMs: 30 } });
    const b = outcome({ server: { ...serverRun(1), computeMs: 50 } });
    expect(serverComputeMedian([a, b, outcome()])).toBe(40);
  });
});
