import { buildDetectionScanRecord } from '../../services/detectionScanRecord';
import type { ScanOutcome } from '../../services/detectionScanRecord';
import type { Detection } from '../../services/postprocess';

const det: Detection = { classIndex: 0, className: 'person', confidence: 0.9, box: [0, 0, 1, 1] };

// Every field the server's DetectionScanRequest declares.
const CONTRACT_FIELDS = [
  'photo_source',
  'sample_image_id',
  'image_width',
  'image_height',
  'payload_bytes',
  'image_score',
  'threshold',
  'budget_ms',
  'phone_ms',
  'remaining_budget_ms',
  'predicted_round_trip_ms',
  'estimate_age_ms',
  'estimate_samples',
  'estimate_offload_samples',
  'estimate_probe_samples',
  'probe_allowance_ms',
  'ping_ms',
  'idle_ms',
  'estimator',
  'estimator_model_id',
  'path',
  'reason',
  'escalation_failed',
  'failure_kind',
  'failure_message',
  'phone_prepare_ms',
  'phone_decode_ms',
  'phone_model_ms',
  'phone_postprocess_ms',
  'server_round_trip_ms',
  'server_compute_ms',
  'server_request_id',
  'total_wait_ms',
  'budget_met',
  'phone_detections',
  'phone_found',
  'server_detections',
  'server_image_score',
  'server_found',
  'known_objects',
  'other_path_recorded',
  'other_path_failure',
].sort();

const base: ScanOutcome = {
  photoSource: 'sample',
  sampleImageId: 7,
  imageWidth: 640,
  imageHeight: 480,
  payloadBytes: 50000,
  imageScore: 0.9,
  threshold: 0.8,
  budgetMs: 500,
  predictedRoundTripMs: 200,
  estimateAgeMs: 1000,
  estimateSamples: 5,
  estimateOffloadSamples: 3,
  estimateProbeSamples: 2,
  probeAllowanceMs: 50,
  pingMs: 40,
  idleMs: 3000,
  estimator: 'model',
  estimatorModelId: '2026-12-01T00:00:00Z',
  cascade: { action: 'answer', reason: 'confident', remainingBudgetMs: 380 },
  path: 'phone',
  reason: 'confident',
  escalationFailure: null,
  phone: {
    prepareMs: 10,
    decodeMs: 20,
    modelMs: 70,
    postprocessMs: 30,
    detections: [det, det],
    score: 0.9,
    found: 2,
  },
  server: null,
  otherPathFailure: null,
  known: 3,
  totalWaitMs: 125,
  budgetMet: true,
};

const server = {
  role: 'escalation' as const,
  roundTripMs: 210,
  computeMs: 80,
  requestId: 'req-1',
  detections: [det, det, det],
  score: 0.95,
  found: 3,
};

function expectAllFields(outcome: ScanOutcome) {
  const record = buildDetectionScanRecord(outcome);
  expect(Object.keys(record).sort()).toEqual(CONTRACT_FIELDS);
  return record;
}

describe('buildDetectionScanRecord', () => {
  it('records a confident phone answer with null server fields', () => {
    const r = expectAllFields(base);
    expect(r).toMatchObject({
      photo_source: 'sample',
      sample_image_id: 7,
      phone_ms: 120,
      remaining_budget_ms: 380,
      path: 'phone',
      reason: 'confident',
      escalation_failed: false,
      failure_kind: null,
      failure_message: null,
      server_round_trip_ms: null,
      server_compute_ms: null,
      server_request_id: null,
      server_detections: null,
      server_image_score: null,
      server_found: null,
      phone_detections: 2,
      phone_found: 2,
      known_objects: 3,
      other_path_recorded: false,
      other_path_failure: null,
      budget_met: true,
      phone_prepare_ms: 10,
      phone_decode_ms: 20,
      phone_model_ms: 70,
      phone_postprocess_ms: 30,
    });
  });

  it('records a server answer from an escalation', () => {
    const r = expectAllFields({
      ...base,
      path: 'server',
      reason: 'fits',
      server,
      cascade: { action: 'escalate', reason: 'fits', remainingBudgetMs: 380 },
    });
    expect(r).toMatchObject({
      path: 'server',
      reason: 'fits',
      server_round_trip_ms: 210,
      server_compute_ms: 80,
      server_request_id: 'req-1',
      server_detections: 3,
      server_image_score: 0.95,
      server_found: 3,
      other_path_recorded: false,
      escalation_failed: false,
    });
  });

  it('records a failed escalation as phone_kept with the failure', () => {
    const r = expectAllFields({
      ...base,
      path: 'phone_kept',
      reason: 'server_failed',
      escalationFailure: { kind: 'timeout', message: 'timed out' },
    });
    expect(r).toMatchObject({
      path: 'phone_kept',
      reason: 'server_failed',
      escalation_failed: true,
      failure_kind: 'timeout',
      failure_message: 'timed out',
      server_round_trip_ms: null,
    });
  });

  it('records a kept phone answer with an other-path server run', () => {
    const r = expectAllFields({
      ...base,
      path: 'phone_kept',
      reason: 'over_budget',
      server: { ...server, role: 'other_path' },
      budgetMs: null,
      budgetMet: true,
      cascade: { action: 'keep', reason: 'over_budget', remainingBudgetMs: null },
    });
    expect(r).toMatchObject({
      path: 'phone_kept',
      reason: 'over_budget',
      other_path_recorded: true,
      server_found: 3,
      budget_ms: null,
      remaining_budget_ms: null,
    });
  });

  it('records the estimate inputs and a calibration photo', () => {
    const r = expectAllFields({ ...base, photoSource: 'calibration' });
    expect(r).toMatchObject({
      photo_source: 'calibration',
      sample_image_id: 7,
      known_objects: 3,
      ping_ms: 40,
      idle_ms: 3000,
      estimator: 'model',
      estimator_model_id: '2026-12-01T00:00:00Z',
    });
    const none = buildDetectionScanRecord({
      ...base,
      pingMs: null,
      idleMs: null,
      estimator: 'fallback',
      estimatorModelId: null,
    });
    expect(none).toMatchObject({
      ping_ms: null,
      idle_ms: null,
      estimator: 'fallback',
      estimator_model_id: null,
    });
  });

  it('records a failed other-path run and a camera photo without ground truth', () => {
    const r = expectAllFields({
      ...base,
      photoSource: 'camera',
      sampleImageId: null,
      known: null,
      phone: { ...base.phone, found: null },
      otherPathFailure: 'network down',
    });
    expect(r).toMatchObject({
      photo_source: 'camera',
      sample_image_id: null,
      known_objects: null,
      phone_found: null,
      other_path_recorded: false,
      other_path_failure: 'network down',
    });
  });

  it('records the other reasons through unchanged', () => {
    for (const reason of ['no_budget', 'no_estimate', 'over_budget'] as const) {
      expect(expectAllFields({ ...base, reason }).reason).toBe(reason);
    }
  });
});
