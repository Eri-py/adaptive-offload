import { MAX_WAIT_MS, runCalibration } from '../../services/calibrationRun';
import type { CalibrationDeps, CalibrationState } from '../../services/calibrationRun';
import type { ScanOutcome } from '../../services/detectionScanRecord';
import type { ChosenPhoto } from '../../services/pickPhoto';
import type { RecordStatus } from '../../services/recordCompletedScan';

const SENT: RecordStatus = { status: 'sent', id: 'abc' };

const photo: ChosenPhoto = { uri: 'file:///c.jpg', source: 'calibration', sample: null };

function outcome(withServer: boolean): ScanOutcome {
  return {
    predictedRoundTripMs: 120,
    payloadBytes: 50000,
    pingMs: 30,
    idleMs: 4000,
    known: 3,
    sampleImageId: 184791,
    otherPathFailure: null,
    phone: { found: 2 },
    server: withServer ? { roundTripMs: 140, found: 3 } : null,
  } as unknown as ScanOutcome;
}

function makeDeps(overrides: Partial<CalibrationDeps> = {}) {
  const calls: string[] = [];
  const waits: number[] = [];
  const states: CalibrationState[] = [];
  const deps: CalibrationDeps = {
    fetchImage: async (i) => {
      calls.push(`fetch${i}`);
      return { ok: true, value: photo };
    },
    wait: async (ms) => {
      waits.push(ms);
    },
    random: () => 0.5,
    scan: async () => {
      calls.push('scan');
      return { ok: true, outcome: outcome(true), record: SENT };
    },
    isStopped: () => false,
    onProgress: (s) => states.push(s),
    ...overrides,
  };
  return { deps, calls, waits, states };
}

const badFetch = async () =>
  ({ ok: false, failure: { kind: 'network', message: 'down' } }) as const;

describe('runCalibration', () => {
  it('runs fetch, wait, scan in order for each image and counts them', async () => {
    const { deps, calls, waits, states } = makeDeps();
    const result = await runCalibration(2, deps);
    expect(calls).toEqual(['fetch0', 'scan', 'fetch1', 'scan']);
    expect(waits.reduce((a, b) => a + b, 0)).toBeCloseTo(2 * 0.5 * MAX_WAIT_MS);
    expect(result.end).toBe('completed');
    expect(result.state).toMatchObject({ done: 2, recorded: 2, failed: 0, length: 2 });
    expect(result.state.endedAt).not.toBeNull();
    expect(result.state).toMatchObject({
      predictedRoundTripMs: 120,
      measuredRoundTripMs: 140,
      pingMs: 30,
      payloadBytes: 50000,
      idleMs: 4000,
      phoneFound: 2,
      serverFound: 3,
      imageId: 184791,
    });
    expect(states.some((s) => s.step === 'waiting' && s.waitLeftMs > 0)).toBe(true);
  });

  it('keeps the wait within 0 to 20000 ms', async () => {
    for (const r of [0, 1, 1.5, -1]) {
      const { deps, waits } = makeDeps({ random: () => r });
      await runCalibration(1, deps);
      const total = waits.reduce((a, b) => a + b, 0);
      expect(total).toBeGreaterThanOrEqual(0);
      expect(total).toBeLessThanOrEqual(MAX_WAIT_MS);
    }
  });

  it('stops after three consecutive failures with the last reason', async () => {
    const { deps } = makeDeps({ fetchImage: badFetch });
    const result = await runCalibration(10, deps);
    expect(result.end).toBe('stopped_failures');
    expect(result.lastFailure).toBe('down');
    expect(result.state.failed).toBe(3);
  });

  it('stops after three failures in a row even when a no-server outcome is among them', async () => {
    // Scans: fail, no-server, fail. Each counts as failed, so three in a row stop the run.
    const sequence = ['fail', 'noserver', 'fail', 'success'];
    let n = 0;
    const { deps } = makeDeps({
      scan: async () => {
        const step = sequence[n++];
        if (step === 'success') return { ok: true, outcome: outcome(true), record: SENT };
        return step === 'noserver'
          ? { ok: true, outcome: outcome(false), record: SENT }
          : { ok: false, error: 'scan broke' };
      },
    });
    const result = await runCalibration(6, deps);
    expect(result.end).toBe('stopped_failures');
    expect(result.lastFailure).toBe('scan broke');
    expect(result.state).toMatchObject({ recorded: 0, failed: 3 });
  });

  it('does not stop on failures that are not consecutive', async () => {
    let n = 0;
    const { deps } = makeDeps({
      scan: async () => {
        n += 1;
        return n % 3 === 0
          ? { ok: false, error: 'x' }
          : { ok: true, outcome: outcome(true), record: SENT };
      },
    });
    const result = await runCalibration(6, deps);
    expect(result.end).toBe('completed');
    expect(result.state).toMatchObject({ recorded: 4, failed: 2, done: 6 });
  });

  it('counts a scan whose record was dropped as failed, and stops after three', async () => {
    const dropped: RecordStatus = { status: 'dropped', reason: 'server down' };
    const { deps } = makeDeps({
      scan: async () => ({ ok: true, outcome: outcome(true), record: dropped }),
    });
    const result = await runCalibration(6, deps);
    expect(result.end).toBe('stopped_failures');
    expect(result.lastFailure).toContain('server down');
    expect(result.state).toMatchObject({ recorded: 0, failed: 3 });
  });

  it('does not let a dropped record reset the failure streak', async () => {
    const dropped: RecordStatus = { status: 'dropped', reason: 'server down' };
    const records = [dropped, dropped, SENT, dropped];
    let n = 0;
    const { deps } = makeDeps({
      scan: async () => ({ ok: true, outcome: outcome(true), record: records[n++] }),
    });
    const result = await runCalibration(4, deps);
    expect(result.end).toBe('completed');
    expect(result.state).toMatchObject({ recorded: 1, failed: 3, done: 4 });
  });

  it('ends as stopped_user when stopped mid-wait, without scanning', async () => {
    let stopped = false;
    const { deps, calls } = makeDeps({
      random: () => 1,
      wait: async () => {
        stopped = true;
      },
      isStopped: () => stopped,
    });
    const result = await runCalibration(3, deps);
    expect(result.end).toBe('stopped_user');
    expect(calls).toEqual(['fetch0']);
  });
});
