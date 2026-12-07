import type { ScanOutcome } from './detectionScanRecord';
import type { ClientResult } from './offloadClient';
import type { ChosenPhoto } from './pickPhoto';
import type { RecordStatus } from './recordCompletedScan';

// Random pause before each scan so the idle time the model sees is spread over this range.
export const MAX_WAIT_MS = 20000;
export const MAX_CONSECUTIVE_FAILURES = 3;
const TICK_MS = 250;

export type CalibrationStep = 'downloading' | 'waiting' | 'scanning';
export type CalibrationEnd = 'completed' | 'stopped_user' | 'stopped_failures';

export type CalibrationState = {
  done: number;
  length: number;
  recorded: number;
  failed: number;
  step: CalibrationStep;
  waitLeftMs: number;
  predictedRoundTripMs: number | null;
  measuredRoundTripMs: number | null;
  pingMs: number | null;
  payloadBytes: number | null;
  idleMs: number | null;
  phoneFound: number | null;
  serverFound: number | null;
  known: number | null;
  imageId: number | null;
  startedAt: number;
  endedAt: number | null;
};

export type CalibrationResult = {
  end: CalibrationEnd;
  lastFailure: string | null;
  state: CalibrationState;
};

// `record` is how the scan's own record POST ended, so a dropped record can count as failed.
export type ScanResult =
  { ok: true; outcome: ScanOutcome; record: RecordStatus } | { ok: false; error: string };

export type CalibrationDeps = {
  fetchImage: (index: number) => Promise<ClientResult<ChosenPhoto>>;
  wait: (ms: number) => Promise<void>;
  random: () => number;
  scan: (photo: ChosenPhoto) => Promise<ScanResult>;
  isStopped: () => boolean;
  onProgress: (state: CalibrationState) => void;
  now?: () => number;
};

export async function runCalibration(
  length: number,
  deps: CalibrationDeps,
): Promise<CalibrationResult> {
  const now = deps.now ?? Date.now;
  const state: CalibrationState = {
    done: 0,
    length,
    recorded: 0,
    failed: 0,
    step: 'downloading',
    waitLeftMs: 0,
    predictedRoundTripMs: null,
    measuredRoundTripMs: null,
    pingMs: null,
    payloadBytes: null,
    idleMs: null,
    phoneFound: null,
    serverFound: null,
    known: null,
    imageId: null,
    startedAt: now(),
    endedAt: null,
  };
  const emit = (): void => deps.onProgress({ ...state });
  const finish = (end: CalibrationEnd, lastFailure: string | null): CalibrationResult => {
    state.endedAt = now();
    emit();
    return { end, lastFailure, state: { ...state } };
  };

  let consecutive = 0;
  let lastFailure: string | null = null;
  const fail = (reason: string): void => {
    consecutive += 1;
    lastFailure = reason;
    state.failed += 1;
    state.done += 1;
  };

  for (let index = 0; index < length; index += 1) {
    if (deps.isStopped()) return finish('stopped_user', lastFailure);

    state.step = 'downloading';
    state.waitLeftMs = 0;
    emit();
    const fetched = await deps.fetchImage(index);
    if (!fetched.ok) {
      fail(fetched.failure.message);
      if (consecutive >= MAX_CONSECUTIVE_FAILURES) return finish('stopped_failures', lastFailure);
      continue;
    }

    const totalWaitMs = Math.min(MAX_WAIT_MS, Math.max(0, deps.random() * MAX_WAIT_MS));
    const stopped = await countdown(totalWaitMs, state, deps, emit);
    if (stopped) return finish('stopped_user', lastFailure);

    state.step = 'scanning';
    state.waitLeftMs = 0;
    emit();
    const scanned = await deps.scan(fetched.value);
    if (!scanned.ok) {
      fail(scanned.error);
    } else {
      const { outcome, record } = scanned;
      const { server } = outcome;
      if (server == null) {
        fail(outcome.otherPathFailure ?? 'The scan had no server round trip');
      } else if (record.status === 'dropped') {
        fail(`The scan record was not saved: ${record.reason}`);
      } else {
        consecutive = 0;
        state.recorded += 1;
        state.done += 1;
        state.predictedRoundTripMs = outcome.predictedRoundTripMs;
        state.measuredRoundTripMs = server.roundTripMs;
        state.pingMs = outcome.pingMs;
        state.payloadBytes = outcome.payloadBytes;
        state.idleMs = outcome.idleMs;
        state.phoneFound = outcome.phone.found;
        state.serverFound = server.found;
        state.known = outcome.known;
        state.imageId = outcome.sampleImageId;
      }
    }
    if (consecutive >= MAX_CONSECUTIVE_FAILURES) return finish('stopped_failures', lastFailure);
  }
  return finish('completed', lastFailure);
}

// Counts the pause down in ticks so progress shows it and a stop request ends it promptly.
async function countdown(
  totalMs: number,
  state: CalibrationState,
  deps: CalibrationDeps,
  emit: () => void,
): Promise<boolean> {
  state.step = 'waiting';
  let left = totalMs;
  while (left > 0) {
    state.waitLeftMs = left;
    emit();
    if (deps.isStopped()) return true;
    const slice = Math.min(TICK_MS, left);
    await deps.wait(slice);
    left -= slice;
  }
  state.waitLeftMs = 0;
  return deps.isStopped();
}
