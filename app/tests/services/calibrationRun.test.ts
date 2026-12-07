import { MAX_WAIT_MS, runCalibration } from '../../services/calibrationRun';
import type { CalibrationDeps, CalibrationState } from '../../services/calibrationRun';
import type { ScanOutcome } from '../../services/detectionScanRecord';
import type { ChosenPhoto } from '../../services/pickPhoto';

const photo: ChosenPhoto = { uri: 'file:///c.jpg', source: 'calibration', sample: null };

function outcome(withServer: boolean): ScanOutcome {
  return {
    predictedRoundTripMs: 120,
    payloadBytes: 50000,
    pingMs: 30,
    idleMs: 4000,
    known: 3,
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
      return { ok: true, outcome: outcome(true) };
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

  it('does not stop on non-consecutive failures, and no-server outcomes count as failed', async () => {
    // fail, no-server, fail, fail, fail: the first success never comes, so three in a row stop it.
    const sequence = [false, 'noserver', false, false, false, true];
    let n = 0;
    const { deps } = makeDeps({
      scan: async () => {
        const step = sequence[n++];
        if (step === true) return { ok: true, outcome: outcome(true) };
        return step === 'noserver'
          ? { ok: true, outcome: outcome(false) }
          : { ok: false, error: 'scan broke' };
      },
    });
    const result = await runCalibration(6, deps);
    expect(result.end).toBe('stopped_failures');
    expect(result.lastFailure).toBe('scan broke');
    expect(result.state).toMatchObject({ recorded: 0, failed: 3 });

    let m = 0;
    const second = makeDeps({
      scan: async () => {
        m += 1;
        return m % 3 === 0 ? { ok: false, error: 'x' } : { ok: true, outcome: outcome(true) };
      },
    });
    const ok = await runCalibration(6, second.deps);
    expect(ok.end).toBe('completed');
    expect(ok.state).toMatchObject({ recorded: 4, failed: 2, done: 6 });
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
