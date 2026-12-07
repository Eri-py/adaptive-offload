import { decideCascade } from './cascadeRule';
import type { LocalDetection } from './localDetector';
import type { NetworkEstimate } from './networkEstimate';
import type { ClientResult, DetectOutcome, OffloadFailure } from './offloadClient';
import type { ChosenPhoto } from './pickPhoto';
import type { PreparedPhoto } from './preparePhoto';
import type { Detection } from './postprocess';
import { imageScore } from './postprocess';
import { countFound } from './sampleAccuracy';
import { phoneMsOf } from './detectionScanRecord';
import type { ScanOutcome, ScanPath, ScanReason, ServerRun } from './detectionScanRecord';

// Only types come from the native-backed modules above, so Jest can load this file; everything
// native arrives through `CascadeDeps`.

export type CascadeOptions = {
  budgetMs: number | null;
  threshold: number;
  recordOtherPath: boolean;
};

// What the user is shown, handed over the moment the answer exists.
export type ShownAnswer = {
  path: ScanPath;
  reason: ScanReason;
  detections: Detection[];
  totalWaitMs: number;
};

export type CascadeDeps = {
  detectOnPhone: (bytes: Uint8Array) => Promise<LocalDetection>;
  detectOnServer: (bytes: Uint8Array) => Promise<ClientResult<DetectOutcome>>;
  getEstimate: (payloadBytes: number | null) => NetworkEstimate;
  recordOffload: (roundTripMs: number) => void;
  now: () => number;
  onAnswer: (answer: ShownAnswer) => void;
};

// A phone run that throws leaves nothing to show, so it is a scan failure, not an outcome.
// No record is posted for it: the record schema requires the phone fields.
export type CascadeResult = { ok: true; outcome: ScanOutcome } | { ok: false; error: string };

type PhotoSample = ChosenPhoto['sample'];

function errorText(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

// A server call that throws is reported like any other failed call.
async function callServer(
  deps: CascadeDeps,
  bytes: Uint8Array,
): Promise<ClientResult<DetectOutcome>> {
  try {
    return await deps.detectOnServer(bytes);
  } catch (error) {
    const failure: OffloadFailure = {
      kind: 'network',
      message: `Server call failed unexpectedly: ${errorText(error)}`,
    };
    return { ok: false, failure };
  }
}

function foundOn(sample: PhotoSample, detections: readonly Detection[]): number | null {
  return sample == null ? null : countFound(detections, sample.groundTruth).found;
}

function serverRunOf(
  role: ServerRun['role'],
  value: DetectOutcome,
  sample: PhotoSample,
): ServerRun {
  return {
    role,
    roundTripMs: value.roundTripMs,
    computeMs: value.serverComputeMs,
    requestId: value.requestId,
    detections: value.detections,
    score: imageScore(value.detections),
    found: foundOn(sample, value.detections),
  };
}

// The display must never break a scan that already has its answer.
function announce(deps: CascadeDeps, answer: ShownAnswer): void {
  try {
    deps.onAnswer(answer);
  } catch (error) {
    console.warn('onAnswer failed', error);
  }
}

export async function runCascadeScan(
  photo: ChosenPhoto,
  prepared: PreparedPhoto,
  options: CascadeOptions,
  deps: CascadeDeps,
): Promise<CascadeResult> {
  const { sample } = photo;
  const { budgetMs, threshold } = options;

  // Read once, before the phone runs; the decision below uses this same snapshot.
  let estimate: NetworkEstimate;
  try {
    estimate = deps.getEstimate(prepared.byteCount);
  } catch (error) {
    return { ok: false, error: `Network estimate unavailable: ${errorText(error)}` };
  }

  const startedAt = deps.now();
  let local: LocalDetection;
  try {
    local = await deps.detectOnPhone(prepared.bytes);
  } catch (error) {
    return { ok: false, error: errorText(error) };
  }
  const phone = {
    prepareMs: prepared.prepareMs,
    decodeMs: local.decodeMs,
    modelMs: local.modelMs,
    postprocessMs: local.postprocessMs,
    detections: local.detections,
    score: local.score,
    found: foundOn(sample, local.detections),
  };

  const cascade = decideCascade({
    imageScore: local.score,
    threshold,
    budgetMs,
    phoneMs: phoneMsOf(phone),
    predictedRoundTripMs: estimate.predictedOffloadMs,
  });

  let path: ScanPath = cascade.action === 'keep' ? 'phone_kept' : 'phone';
  let reason: ScanReason = cascade.reason;
  let server: ServerRun | null = null;
  let escalationFailure: OffloadFailure | null = null;
  let serverAttempted = false;
  let shown = local.detections;

  if (cascade.action === 'escalate') {
    serverAttempted = true;
    const result = await callServer(deps, prepared.bytes);
    if (result.ok) {
      path = 'server';
      server = serverRunOf('escalation', result.value, sample);
      shown = result.value.detections;
      deps.recordOffload(result.value.roundTripMs);
    } else {
      path = 'phone_kept';
      reason = 'server_failed';
      escalationFailure = result.failure;
    }
  }

  // Wall clock from the phone starting to the answer; a failed attempt's time is included.
  const totalWaitMs = deps.now() - startedAt;
  announce(deps, { path, reason, detections: shown, totalWaitMs });

  // Only after the answer is out, and never a second call to a server the cascade already used.
  let otherPathFailure: string | null = null;
  if (options.recordOtherPath && !serverAttempted) {
    const result = await callServer(deps, prepared.bytes);
    if (result.ok) server = serverRunOf('other_path', result.value, sample);
    else otherPathFailure = result.failure.message;
  }

  return {
    ok: true,
    outcome: {
      photoSource: photo.source,
      sampleImageId: sample?.imageId ?? null,
      imageWidth: prepared.width,
      imageHeight: prepared.height,
      payloadBytes: prepared.byteCount,
      imageScore: local.score,
      threshold,
      budgetMs,
      predictedRoundTripMs: estimate.predictedOffloadMs,
      estimateAgeMs: estimate.ageMs,
      estimateSamples: estimate.sampleCount,
      estimateOffloadSamples: estimate.offloadSamples,
      estimateProbeSamples: estimate.probeSamples,
      probeAllowanceMs: estimate.probeAllowanceMs,
      pingMs: estimate.pingMs,
      idleMs: estimate.idleMs,
      estimator: estimate.estimator,
      estimatorModelId: estimate.estimatorModelId,
      cascade,
      path,
      reason,
      escalationFailure,
      phone,
      server,
      otherPathFailure,
      known: sample == null ? null : sample.groundTruth.length,
      totalWaitMs,
      budgetMet: budgetMs === null || totalWaitMs <= budgetMs,
    },
  };
}
