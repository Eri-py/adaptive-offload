import { useCallback, useEffect, useRef, useState } from 'react';
import { preloadLocalModel, runLocalInference } from '../services/localInference';
import { classifyImage } from '../services/offloadClient';
import type { OffloadFailure } from '../services/offloadClient';
import type { NetworkEstimate } from '../services/networkEstimate';
import type { ChosenPhoto } from '../services/pickPhoto';
import { prepareImage } from '../services/prepareImage';
import type { PreparedImage } from '../services/prepareImage';
import { decideRoute } from '../services/routingRule';
import type { RouteDecision, RoutePath } from '../services/routingRule';
import { postScanRecord } from '../services/scanRecordClient';
import type { ScanRecord } from '../services/scanRecordClient';

export type PathName = RoutePath;

// Both paths normalise to this so one component can render either.
export interface PathResult {
  species: string;
  classIndex: number;
  maxProbability: number;
  top2Margin: number;
  top3: { index: number; name: string; probability: number }[];
  // What the user waits for: local decode+tensor+model, or the offload round trip.
  latencyMs: number;
  // Model-only time: on-device model.run, or the server's own compute.
  // Remainder is latencyMs - modelMs: decode/tensor locally; on offload, transfer plus server overhead.
  modelMs: number;
  // The server's id for this request; null locally or when the server did not log it.
  requestId: string | null;
}

export type PathState =
  | { status: 'idle' }
  | { status: 'running' }
  | { status: 'done'; result: PathResult }
  | { status: 'failed'; reason: string };

// 'running' = a follow-up (rejected path, record) is still in flight after the answer.
export type ScanPhase = 'idle' | 'preparing' | 'running' | 'answered' | 'settled' | 'prepare-failed';

// What was decided and from what, fixed before any inference runs.
export interface ScanDecision {
  route: RouteDecision;
  ageMs: number | null;
  sampleCount: number;
  offloadSamples: number;
  probeSamples: number;
  probeAllowanceMs: number;
}

export type RecordState =
  | { status: 'idle' }
  | { status: 'sending' }
  | { status: 'sent'; id: string }
  | { status: 'dropped'; reason: string };

export interface Verdict {
  right: boolean;
  detail?: string;
}

// Present only when both paths produced a result, so there is something to compare.
export interface DecisionVerdict {
  latency: Verdict;
  accuracy: Verdict | null;
  bothFitBudget: boolean;
}

export interface ScanOptions {
  budgetMs: number | null;
  recordOtherPath: boolean;
  // Bundled sample filename, if any; goes into the record only.
  photoFile: string | null;
}

export interface ScanState {
  phase: ScanPhase;
  photo: ChosenPhoto | null;
  prepared: PreparedImage | null;
  byteCount: number | null;
  prepareError: string | null;
  decision: ScanDecision | null;
  // The path the decision named.
  chosen: PathState;
  // The on-device run after a failed offload; idle otherwise.
  fallback: PathState;
  // The rejected path, run after the answer; idle unless recording it.
  other: PathState;
  // Failed attempt plus any fallback; null until the answer is in. Excludes preparation and recording.
  totalWaitedMs: number | null;
  budgetMet: boolean | null;
  verdict: DecisionVerdict | null;
  record: RecordState;
}

export interface UseScan extends ScanState {
  startScan: (photo: ChosenPhoto, options: ScanOptions) => Promise<void>;
  reset: () => void;
  // Why the on-device model failed to load, or null; visible before the first scan.
  modelError: string | null;
}

export interface UseScanInputs {
  // Called immediately before deciding; must be synchronous and never measure anything.
  getEstimate: () => NetworkEstimate;
  // Contributes a completed offload's round trip to the monitor.
  recordOffload: (latencyMs: number) => void;
}

const INITIAL: ScanState = {
  phase: 'idle',
  photo: null,
  prepared: null,
  byteCount: null,
  prepareError: null,
  decision: null,
  chosen: { status: 'idle' },
  fallback: { status: 'idle' },
  other: { status: 'idle' },
  totalWaitedMs: null,
  budgetMet: null,
  verdict: null,
  record: { status: 'idle' },
};

function describeOffloadFailure(failure: OffloadFailure): string {
  switch (failure.kind) {
    case 'timeout':
      return `Server did not answer in time (${failure.message}).`;
    case 'network':
      return `Server unreachable: ${failure.message}`;
    case 'http':
      return `Server returned ${failure.status}: ${failure.message}`;
    case 'invalid-response':
      return `Server sent an unusable reply: ${failure.message}`;
  }
}

async function runLocalPath(bytes: Uint8Array): Promise<PathState> {
  try {
    const r = await runLocalInference(bytes);
    return {
      status: 'done',
      result: {
        species: r.species,
        classIndex: r.class_index,
        maxProbability: r.max_probability,
        top2Margin: r.top2_margin,
        top3: r.top3,
        latencyMs: r.total_ms,
        modelMs: r.compute_ms,
        requestId: null,
      },
    };
  } catch (error) {
    return { status: 'failed', reason: `On-device inference failed: ${String(error)}` };
  }
}

async function runOffloadPath(bytes: Uint8Array): Promise<PathState> {
  try {
    const outcome = await classifyImage(bytes);
    if (!outcome.ok) return { status: 'failed', reason: describeOffloadFailure(outcome.failure) };
    const { response, roundTripMs, serverComputeMs, requestId } = outcome.value;
    return {
      status: 'done',
      result: {
        species: response.species,
        classIndex: response.class_index,
        maxProbability: response.max_probability,
        top2Margin: response.top2_margin,
        top3: response.top3,
        latencyMs: roundTripMs,
        modelMs: serverComputeMs,
        requestId,
      },
    };
  } catch (error) {
    // classifyImage should never throw; this keeps a bug from rejecting the scan.
    return { status: 'failed', reason: `Offload failed unexpectedly: ${String(error)}` };
  }
}

function runPath(path: RoutePath, bytes: Uint8Array): Promise<PathState> {
  return path === 'local' ? runLocalPath(bytes) : runOffloadPath(bytes);
}

// Lets React commit and the screen paint before a blocking step (local decode is ~80 ms of JS).
function afterPaint(): Promise<void> {
  return new Promise((resolve) => {
    requestAnimationFrame(() => setTimeout(resolve, 0));
  });
}

function isCorrect(state: PathState, trueLabel: number | null): boolean | null {
  if (state.status !== 'done' || trueLabel === null) return null;
  return state.result.classIndex === trueLabel;
}

// Reports only; nothing here feeds back into the decision, the answer or the cost.
export function judgeDecision(
  answer: PathState,
  other: PathState,
  budgetMs: number | null,
  trueLabel: number | null,
): DecisionVerdict | null {
  if (answer.status !== 'done' || other.status !== 'done') return null;
  const a = answer.result;
  const o = other.result;
  // A tie is not a loss: waiting the same for the same answer means the choice cost nothing.
  const latencyRight = a.latencyMs <= o.latencyMs;
  const latency: Verdict = latencyRight
    ? { right: true }
    : { right: false, detail: `by ${Math.round(a.latencyMs - o.latencyMs)} ms` };
  let accuracy: Verdict | null = null;
  if (trueLabel !== null) {
    const answerRight = a.classIndex === trueLabel;
    const otherRight = o.classIndex === trueLabel;
    accuracy = { right: answerRight || !otherRight };
  }
  const bothFitBudget = budgetMs !== null && a.latencyMs <= budgetMs && o.latencyMs <= budgetMs;
  return { latency, accuracy, bothFitBudget };
}

interface RecordInputs {
  decision: ScanDecision;
  options: ScanOptions;
  photo: ChosenPhoto;
  payloadBytes: number;
  chosen: PathState;
  fallback: PathState;
  other: PathState;
  totalWaitedMs: number;
  budgetMet: boolean;
}

function buildRecord(i: RecordInputs): ScanRecord {
  const { decision, photo, chosen, fallback, other } = i;
  const trueLabel = photo.trueSpecies === null ? null : photo.trueSpecies.label;
  const offloadAttempted = decision.route.path === 'offload';
  const offloadFailed = offloadAttempted && chosen.status === 'failed';
  const fellBack = offloadFailed;
  // After a fallback the answer is the local run alone; chosen_path still says what was decided.
  const answer = fellBack ? fallback : chosen;
  const failed = [chosen, fallback].find((s) => s.status === 'failed');
  const a = answer.status === 'done' ? answer.result : null;
  const o = other.status === 'done' ? other.result : null;
  return {
    budget_ms: decision.route.budgetMs,
    predicted_offload_ms: decision.route.predictedOffloadMs,
    estimate_age_ms: decision.ageMs,
    estimate_samples: decision.sampleCount,
    estimate_offload_samples: decision.offloadSamples,
    estimate_probe_samples: decision.probeSamples,
    probe_allowance_ms: decision.probeAllowanceMs,
    payload_bytes: i.payloadBytes,
    chosen_path: decision.route.path,
    offload_attempted: offloadAttempted,
    offload_failed: offloadFailed,
    fell_back_to_local: fellBack,
    failure_reason: failed?.status === 'failed' ? failed.reason : null,
    total_waited_ms: i.totalWaitedMs,
    budget_met: i.budgetMet,
    chosen_predicted_label: a?.classIndex ?? null,
    chosen_predicted_name: a?.species ?? null,
    chosen_max_probability: a?.maxProbability ?? null,
    chosen_top2_margin: a?.top2Margin ?? null,
    chosen_latency_ms: a?.latencyMs ?? null,
    chosen_model_ms: a?.modelMs ?? null,
    chosen_correct: isCorrect(answer, trueLabel),
    other_path_recorded: other.status === 'done' || other.status === 'failed',
    other_predicted_label: o?.classIndex ?? null,
    other_predicted_name: o?.species ?? null,
    other_max_probability: o?.maxProbability ?? null,
    other_top2_margin: o?.top2Margin ?? null,
    other_latency_ms: o?.latencyMs ?? null,
    other_correct: isCorrect(other, trueLabel),
    true_label: trueLabel,
    true_species: photo.trueSpecies === null ? null : photo.trueSpecies.name,
    photo_source: photo.source,
    photo_file: i.options.photoFile,
    // Only a chosen, completed offload: that is the row whose timing this record's latency matches.
    classify_request_id: !offloadFailed && offloadAttempted && a !== null ? a.requestId : null,
  };
}

export function useScan({ getEstimate, recordOffload }: UseScanInputs): UseScan {
  const [state, setState] = useState<ScanState>(INITIAL);
  // Bumped per scan and on reset so a stale scan cannot overwrite a newer one.
  const scanId = useRef(0);
  const [modelError, setModelError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    // Warm the model now so the first scan does not pay for load and warmup.
    preloadLocalModel()
      .then((status) => {
        if (active && !status.ok) setModelError(status.error);
      })
      .catch((error: unknown) => {
        if (active) setModelError(`On-device model preload failed: ${String(error)}`);
      });
    return () => {
      active = false;
      scanId.current += 1;
    };
  }, []);

  const reset = useCallback((): void => {
    scanId.current += 1;
    setState(INITIAL);
  }, []);

  const startScan = useCallback(
    async (photo: ChosenPhoto, options: ScanOptions): Promise<void> => {
      scanId.current += 1;
      const id = scanId.current;
      const isCurrent = (): boolean => scanId.current === id;
      const patch = (next: Partial<ScanState>): void => {
        if (isCurrent()) setState((prev) => ({ ...prev, ...next }));
      };

      setState({ ...INITIAL, phase: 'preparing', photo });

      let prepared: PreparedImage;
      try {
        prepared = await prepareImage(photo.uri);
      } catch (error) {
        patch({ phase: 'prepare-failed', prepareError: `Could not prepare the photo: ${String(error)}` });
        return;
      }

      // One view over one buffer: every path gets these exact bytes, with no second conversion.
      const bytes = new Uint8Array(prepared.jpegBytes);

      // Decide from the cache alone, before any inference. Nothing is awaited from here until
      // the chosen path itself runs, so the estimate cannot move under the decision.
      const estimate = getEstimate();
      const route = decideRoute(options.budgetMs, estimate.predictedOffloadMs);
      const decision: ScanDecision = {
        route,
        ageMs: estimate.ageMs,
        sampleCount: estimate.sampleCount,
        offloadSamples: estimate.offloadSamples,
        probeSamples: estimate.probeSamples,
        probeAllowanceMs: estimate.probeAllowanceMs,
      };
      const rejected: RoutePath = route.path === 'offload' ? 'local' : 'offload';
      patch({
        phase: 'running',
        prepared,
        byteCount: prepared.byteCount,
        decision,
        chosen: { status: 'running' },
      });

      // Local decode blocks the JS thread, so let the decision paint first. The decision is
      // already fixed; this only delays the start of the timed run, not what is timed.
      if (route.path === 'local') await afterPaint();

      const trueLabel = photo.trueSpecies === null ? null : photo.trueSpecies.label;
      const chosenStart = performance.now();
      const chosen = await runPath(route.path, bytes);
      const chosenWallMs = performance.now() - chosenStart;
      if (route.path === 'offload' && chosen.status === 'done') recordOffload(chosen.result.latencyMs);

      // A failed offload falls back to the device. A failed device run never escalates.
      let fallback: PathState = { status: 'idle' };
      let fallbackWallMs = 0;
      const fellBack = route.path === 'offload' && chosen.status === 'failed';
      if (fellBack) {
        patch({ chosen, fallback: { status: 'running' } });
        await afterPaint();
        const fallbackStart = performance.now();
        fallback = await runLocalPath(bytes);
        // A failed run has no latency of its own, so its wall time stands in for the wait.
        fallbackWallMs = performance.now() - fallbackStart;
        if (fallback.status === 'done') setModelError(null);
      }

      const answer = fellBack ? fallback : chosen;
      // Failed attempt (wall) plus the local run (its own latency); no fallback: the path's latency.
      let totalWaitedMs: number;
      if (fellBack) {
        totalWaitedMs =
          chosenWallMs + (fallback.status === 'done' ? fallback.result.latencyMs : fallbackWallMs);
      } else {
        totalWaitedMs = chosen.status === 'done' ? chosen.result.latencyMs : chosenWallMs;
      }
      // With no budget the wait always fits; with one, only an answer inside it counts as met.
      const budgetMet =
        options.budgetMs === null || (answer.status === 'done' && totalWaitedMs <= options.budgetMs);
      if (route.path === 'local' && chosen.status === 'done') setModelError(null);

      patch({
        phase: 'answered',
        chosen,
        fallback,
        totalWaitedMs,
        budgetMet,
        other:
          options.recordOtherPath && !fellBack ? { status: 'running' } : { status: 'idle' },
      });

      // The rejected path runs only now, with the answer already in state. After a fallback the
      // device has already run, so there is nothing left to record.
      let other: PathState = { status: 'idle' };
      if (options.recordOtherPath && !fellBack && isCurrent()) {
        await afterPaint();
        other = await runPath(rejected, bytes);
        patch({
          other,
          verdict: judgeDecision(answer, other, options.budgetMs, trueLabel),
        });
      }
      patch({ phase: 'settled', record: { status: 'sending' } });

      // Sent last, so recording can never lengthen the scan; a failure drops it, nothing retries.
      // The yield makes "after the answer is on screen" explicit rather than a flush-timing accident.
      await afterPaint();
      const record = buildRecord({
        decision,
        options,
        photo,
        payloadBytes: prepared.byteCount,
        chosen,
        fallback,
        other,
        totalWaitedMs,
        budgetMet,
      });
      const sent = await postScanRecord(record);
      patch({
        record: sent.sent
          ? { status: 'sent', id: sent.id }
          : { status: 'dropped', reason: sent.reason },
      });
    },
    [getEstimate, recordOffload],
  );

  return { ...state, modelError, startScan, reset };
}
