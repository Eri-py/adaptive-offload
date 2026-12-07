import { runCascadeScan } from '../../services/cascadeScan';
import type { CascadeDeps, CascadeOptions, ShownAnswer } from '../../services/cascadeScan';
import type { LocalDetection } from '../../services/localDetector';
import type { NetworkEstimate } from '../../services/networkEstimate';
import type { ClientResult, DetectOutcome } from '../../services/offloadClient';
import type { ChosenPhoto } from '../../services/pickPhoto';
import type { PreparedPhoto } from '../../services/preparePhoto';
import type { Detection } from '../../services/postprocess';
import type { ScanOutcome } from '../../services/detectionScanRecord';

const person = (confidence: number, box: [number, number, number, number]): Detection => ({
  classIndex: 0,
  className: 'person',
  confidence,
  box,
});

const photo: ChosenPhoto = {
  uri: 'file:///p.jpg',
  source: 'sample',
  sample: {
    file: 'a.jpg',
    imageId: 7,
    width: 640,
    height: 480,
    groundTruth: [
      { class_name: 'person', box: [0, 0, 100, 100] },
      { class_name: 'person', box: [200, 200, 300, 300] },
    ],
  },
};
const prepared: PreparedPhoto = {
  bytes: new Uint8Array([1, 2, 3]),
  width: 640,
  height: 480,
  byteCount: 3,
  prepareMs: 12,
};

const estimateWith = (predictedOffloadMs: number | null): NetworkEstimate => ({
  predictedOffloadMs,
  sampleCount: predictedOffloadMs === null ? 0 : 2,
  offloadSamples: 1,
  probeSamples: predictedOffloadMs === null ? 0 : 1,
  probeAllowanceMs: 40,
  ageMs: predictedOffloadMs === null ? null : 500,
  stale: false,
  pingMs: null,
  idleMs: null,
  estimator: 'fallback',
  estimatorModelId: null,
});

// Phone time is 30 ms (decode 10 + model 15 + postprocess 5).
const phoneRun = (score: number, detections: Detection[]): LocalDetection => ({
  detections,
  score,
  decodeMs: 10,
  modelMs: 15,
  postprocessMs: 5,
});

const serverOk = (detections: Detection[]): ClientResult<DetectOutcome> => ({
  ok: true,
  value: { detections, roundTripMs: 100, serverComputeMs: 40, requestId: 'req-1' },
});

type Harness = {
  deps: CascadeDeps;
  events: string[];
  answers: ShownAnswer[];
  detectOnServer: jest.Mock;
  recordOffload: jest.Mock;
  getEstimate: jest.Mock;
};

function harness(opts: {
  phone?: LocalDetection;
  estimate?: number | null;
  server?: () => Promise<ClientResult<DetectOutcome>>;
  clock?: () => number;
}): Harness {
  const events: string[] = [];
  const answers: ShownAnswer[] = [];
  let t = 0;
  const detectOnServer = jest.fn(async () => {
    events.push('server');
    return (opts.server ?? (async () => serverOk([person(0.9, [0, 0, 100, 100])])))();
  });
  const recordOffload = jest.fn();
  const getEstimate = jest.fn(() =>
    estimateWith(opts.estimate === undefined ? 100 : opts.estimate),
  );
  const deps: CascadeDeps = {
    detectOnPhone: async () => {
      events.push('phone');
      return opts.phone ?? phoneRun(0.4, [person(0.4, [0, 0, 100, 100])]);
    },
    detectOnServer,
    getEstimate,
    recordOffload,
    now: opts.clock ?? (() => (t += 10)),
    onAnswer: (answer) => {
      events.push('answer');
      answers.push(answer);
    },
  };
  return { deps, events, answers, detectOnServer, recordOffload, getEstimate };
}

const options = (over: Partial<CascadeOptions> = {}): CascadeOptions => ({
  budgetMs: 500,
  threshold: 0.6,
  recordOtherPath: false,
  ...over,
});

async function run(h: Harness, over: Partial<CascadeOptions> = {}): Promise<ScanOutcome> {
  const result = await runCascadeScan(photo, prepared, options(over), h.deps);
  if (!result.ok) throw new Error(result.error);
  return result.outcome;
}

describe('runCascadeScan', () => {
  it('answers a confident scan on the phone and never calls the server', async () => {
    const h = harness({ phone: phoneRun(0.9, [person(0.9, [0, 0, 100, 100])]) });
    const outcome = await run(h);
    expect(outcome.path).toBe('phone');
    expect(outcome.reason).toBe('confident');
    expect(h.detectOnServer).not.toHaveBeenCalled();
    expect(h.recordOffload).not.toHaveBeenCalled();
    expect(outcome.server).toBeNull();
    expect(outcome.phone.found).toBe(1);
    expect(outcome.known).toBe(2);
  });

  it('reads the estimate once, before the phone runs', async () => {
    const h = harness({});
    await run(h);
    expect(h.getEstimate).toHaveBeenCalledTimes(1);
    expect(h.getEstimate).toHaveBeenCalledWith(3);
    const outcome = await run(harness({ estimate: 123 }));
    expect(outcome.predictedRoundTripMs).toBe(123);
    expect(outcome.estimateSamples).toBe(2);
    expect(outcome.estimateAgeMs).toBe(500);
    expect(outcome).toMatchObject({
      pingMs: null,
      idleMs: null,
      estimator: 'fallback',
      estimatorModelId: null,
    });
  });

  it('escalates when unsure and the round trip fits, then records the offload', async () => {
    const h = harness({});
    const outcome = await run(h);
    expect(outcome.path).toBe('server');
    expect(outcome.reason).toBe('fits');
    expect(outcome.server?.role).toBe('escalation');
    expect(outcome.server?.found).toBe(1);
    expect(h.recordOffload).toHaveBeenCalledWith(100);
    expect(h.answers[0].detections).toEqual(outcome.server?.detections);
    expect(outcome.totalWaitMs).toBeGreaterThan(0);
    expect(outcome.budgetMet).toBe(true);
  });

  it('keeps the phone answer when the round trip is over budget', async () => {
    const h = harness({ estimate: 900 });
    const outcome = await run(h);
    expect(outcome.path).toBe('phone_kept');
    expect(outcome.reason).toBe('over_budget');
    expect(h.detectOnServer).not.toHaveBeenCalled();
  });

  it('keeps the phone answer when there is no estimate', async () => {
    const h = harness({ estimate: null });
    const outcome = await run(h);
    expect(outcome.path).toBe('phone_kept');
    expect(outcome.reason).toBe('no_estimate');
    expect(h.detectOnServer).not.toHaveBeenCalled();
  });

  it('escalates with no budget even without an estimate', async () => {
    const h = harness({ estimate: null });
    const outcome = await run(h, { budgetMs: null });
    expect(outcome.path).toBe('server');
    expect(outcome.reason).toBe('no_budget');
    expect(outcome.budgetMet).toBe(true);
  });

  it('keeps the phone answer and fills the failure fields when the escalation fails', async () => {
    const h = harness({
      server: async () => ({ ok: false, failure: { kind: 'timeout', message: 'too slow' } }),
    });
    const outcome = await run(h);
    expect(outcome.path).toBe('phone_kept');
    expect(outcome.reason).toBe('server_failed');
    expect(outcome.escalationFailure).toEqual({ kind: 'timeout', message: 'too slow' });
    expect(outcome.server).toBeNull();
    expect(h.recordOffload).not.toHaveBeenCalled();
    expect(h.answers[0].detections).toEqual(outcome.phone.detections);
  });

  it('treats a throwing server call as a network failure', async () => {
    const h = harness({
      server: async () => {
        throw new Error('boom');
      },
    });
    const outcome = await run(h);
    expect(outcome.reason).toBe('server_failed');
    expect(outcome.escalationFailure?.kind).toBe('network');
  });

  it('attaches the other path after a phone answer', async () => {
    const h = harness({ phone: phoneRun(0.9, [person(0.9, [0, 0, 100, 100])]) });
    const outcome = await run(h, { recordOtherPath: true });
    expect(outcome.path).toBe('phone');
    expect(outcome.server?.role).toBe('other_path');
    expect(h.detectOnServer).toHaveBeenCalledTimes(1);
    expect(h.recordOffload).not.toHaveBeenCalled();
  });

  it('records a failed other path without a server run', async () => {
    const h = harness({
      phone: phoneRun(0.9, []),
      server: async () => ({ ok: false, failure: { kind: 'network', message: 'down' } }),
    });
    const outcome = await run(h, { recordOtherPath: true });
    expect(outcome.server).toBeNull();
    expect(outcome.otherPathFailure).toBe('down');
    expect(outcome.path).toBe('phone');
  });

  it('makes no second server call after an escalation', async () => {
    const h = harness({});
    const outcome = await run(h, { recordOtherPath: true });
    expect(h.detectOnServer).toHaveBeenCalledTimes(1);
    expect(outcome.server?.role).toBe('escalation');
  });

  it('does not retry the server after a failed escalation', async () => {
    const h = harness({
      server: async () => ({ ok: false, failure: { kind: 'network', message: 'down' } }),
    });
    await run(h, { recordOtherPath: true });
    expect(h.detectOnServer).toHaveBeenCalledTimes(1);
  });

  it('fires onAnswer before the other-path call starts', async () => {
    const h = harness({ phone: phoneRun(0.9, []) });
    await run(h, { recordOtherPath: true });
    expect(h.events).toEqual(['phone', 'answer', 'server']);
  });

  it('marks the budget missed when the wait exceeds it', async () => {
    const h = harness({
      clock: (() => {
        let t = 0;
        return () => (t += 600);
      })(),
    });
    const outcome = await run(h, { budgetMs: 500 });
    expect(outcome.totalWaitMs).toBeGreaterThan(500);
    expect(outcome.budgetMet).toBe(false);
  });

  it('leaves found and known null for a photo without ground truth', async () => {
    const h = harness({});
    const result = await runCascadeScan(
      { ...photo, source: 'camera', sample: null },
      prepared,
      options(),
      h.deps,
    );
    if (!result.ok) throw new Error(result.error);
    expect(result.outcome.known).toBeNull();
    expect(result.outcome.phone.found).toBeNull();
    expect(result.outcome.server?.found).toBeNull();
    expect(result.outcome.sampleImageId).toBeNull();
  });

  it('returns a scan failure, not an outcome, when the phone run throws', async () => {
    const h = harness({});
    h.deps.detectOnPhone = async () => {
      throw new Error('model gone');
    };
    const result = await runCascadeScan(photo, prepared, options(), h.deps);
    expect(result).toEqual({ ok: false, error: 'model gone' });
    expect(h.answers).toHaveLength(0);
  });

  it('still returns the outcome when onAnswer throws', async () => {
    const h = harness({ phone: phoneRun(0.9, []) });
    h.deps.onAnswer = () => {
      throw new Error('ui');
    };
    const warn = jest.spyOn(console, 'warn').mockImplementation(() => {});
    const outcome = await run(h);
    warn.mockRestore();
    expect(outcome.path).toBe('phone');
  });
});
