import type { CascadeDecision, CascadeReason } from './cascadeRule';
import type { OffloadFailure } from './offloadClient';
import type { Detection } from './postprocess';
import type { PhotoSource } from './pickPhoto';

export type ScanPath = 'phone' | 'server' | 'phone_kept';
// The cascade's reasons plus the one only known after the call: the escalation failed.
export type ScanReason = CascadeReason | 'server_failed';

export type PhoneRun = {
  // Outside the budget: reading the photo and resizing it before the clock starts.
  prepareMs: number;
  // Native JPEG decode plus input tensor build.
  decodeMs: number;
  modelMs: number;
  postprocessMs: number;
  detections: Detection[];
  score: number;
  // Ground-truth objects found; null for camera and library photos.
  found: number | null;
};

export type ServerRun = {
  // Whether the server answered the escalation or ran only to be compared against.
  role: 'escalation' | 'other_path';
  roundTripMs: number;
  computeMs: number;
  requestId: string | null;
  detections: Detection[];
  score: number;
  found: number | null;
};

// Everything one scan produced; the record, the summary and the explanation all read this.
export type ScanOutcome = {
  photoSource: PhotoSource;
  sampleImageId: number | null;
  imageWidth: number;
  imageHeight: number;
  payloadBytes: number;

  imageScore: number;
  threshold: number;
  budgetMs: number | null;
  predictedRoundTripMs: number | null;
  estimateAgeMs: number | null;
  estimateSamples: number;
  estimateOffloadSamples: number;
  estimateProbeSamples: number;
  probeAllowanceMs: number;
  // The estimate snapshot's inputs: latest probe, time since any request, and who produced it.
  pingMs: number | null;
  idleMs: number | null;
  estimator: 'model' | 'fallback';
  estimatorModelId: string | null;
  cascade: CascadeDecision;

  // Final answer source and reason; reason is 'server_failed' when an escalation failed.
  path: ScanPath;
  reason: ScanReason;
  escalationFailure: OffloadFailure | null;

  phone: PhoneRun;
  server: ServerRun | null;
  // Why the other-path server run failed, when it was tried and failed.
  otherPathFailure: string | null;

  // Ground-truth object count; null for camera and library photos.
  known: number | null;
  totalWaitMs: number;
  budgetMet: boolean;
};

// Decode + model + postprocess: the phone time the budget is charged for.
export function phoneMsOf(phone: PhoneRun): number {
  return phone.decodeMs + phone.modelMs + phone.postprocessMs;
}

// Field names match the server's DetectionScanRequest, so this stays snake_case on the wire.
export type DetectionScanRecord = {
  photo_source: PhotoSource;
  sample_image_id: number | null;
  image_width: number;
  image_height: number;
  payload_bytes: number;
  image_score: number;
  threshold: number;
  budget_ms: number | null;
  phone_ms: number;
  remaining_budget_ms: number | null;
  predicted_round_trip_ms: number | null;
  estimate_age_ms: number | null;
  estimate_samples: number;
  estimate_offload_samples: number;
  estimate_probe_samples: number;
  probe_allowance_ms: number;
  ping_ms: number | null;
  idle_ms: number | null;
  estimator: 'model' | 'fallback';
  estimator_model_id: string | null;
  path: ScanPath;
  reason: ScanReason;
  escalation_failed: boolean;
  failure_kind: string | null;
  failure_message: string | null;
  phone_prepare_ms: number;
  phone_decode_ms: number;
  phone_model_ms: number;
  phone_postprocess_ms: number;
  server_round_trip_ms: number | null;
  server_compute_ms: number | null;
  server_request_id: string | null;
  total_wait_ms: number;
  budget_met: boolean;
  phone_detections: number;
  phone_found: number | null;
  server_detections: number | null;
  server_image_score: number | null;
  server_found: number | null;
  known_objects: number | null;
  other_path_recorded: boolean;
  other_path_failure: string | null;
};

export function buildDetectionScanRecord(outcome: ScanOutcome): DetectionScanRecord {
  const { phone, server, escalationFailure } = outcome;
  return {
    photo_source: outcome.photoSource,
    sample_image_id: outcome.sampleImageId,
    image_width: outcome.imageWidth,
    image_height: outcome.imageHeight,
    payload_bytes: outcome.payloadBytes,
    image_score: outcome.imageScore,
    threshold: outcome.threshold,
    budget_ms: outcome.budgetMs,
    phone_ms: phoneMsOf(phone),
    remaining_budget_ms: outcome.cascade.remainingBudgetMs,
    predicted_round_trip_ms: outcome.predictedRoundTripMs,
    estimate_age_ms: outcome.estimateAgeMs,
    estimate_samples: outcome.estimateSamples,
    estimate_offload_samples: outcome.estimateOffloadSamples,
    estimate_probe_samples: outcome.estimateProbeSamples,
    probe_allowance_ms: outcome.probeAllowanceMs,
    ping_ms: outcome.pingMs,
    idle_ms: outcome.idleMs,
    estimator: outcome.estimator,
    estimator_model_id: outcome.estimatorModelId,
    path: outcome.path,
    reason: outcome.reason,
    escalation_failed: escalationFailure !== null,
    failure_kind: escalationFailure?.kind ?? null,
    failure_message: escalationFailure?.message ?? null,
    phone_prepare_ms: phone.prepareMs,
    phone_decode_ms: phone.decodeMs,
    phone_model_ms: phone.modelMs,
    phone_postprocess_ms: phone.postprocessMs,
    server_round_trip_ms: server?.roundTripMs ?? null,
    server_compute_ms: server?.computeMs ?? null,
    server_request_id: server?.requestId ?? null,
    total_wait_ms: outcome.totalWaitMs,
    budget_met: outcome.budgetMet,
    phone_detections: phone.detections.length,
    phone_found: phone.found,
    server_detections: server?.detections.length ?? null,
    server_image_score: server?.score ?? null,
    server_found: server?.found ?? null,
    known_objects: outcome.known,
    other_path_recorded: server?.role === 'other_path',
    other_path_failure: outcome.otherPathFailure,
  };
}
