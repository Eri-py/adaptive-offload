import { request } from './offloadClient';
import type { OffloadFailure } from './offloadClient';

// Field names match the server's ScanRecordRequest, so this stays snake_case on the wire.
export type ScanRecord = {
  estimate_samples: number;
  estimate_offload_samples: number;
  estimate_probe_samples: number;
  probe_allowance_ms: number;
  payload_bytes: number;
  chosen_path: 'local' | 'offload';
  offload_attempted: boolean;
  offload_failed: boolean;
  fell_back_to_local: boolean;
  total_waited_ms: number;
  budget_met: boolean;
  other_path_recorded: boolean;
  photo_source: 'camera' | 'library' | 'sample';
  budget_ms?: number | null;
  predicted_offload_ms?: number | null;
  estimate_age_ms?: number | null;
  failure_reason?: string | null;
  chosen_predicted_label?: number | null;
  chosen_predicted_name?: string | null;
  chosen_max_probability?: number | null;
  chosen_top2_margin?: number | null;
  chosen_latency_ms?: number | null;
  chosen_model_ms?: number | null;
  chosen_correct?: boolean | null;
  other_predicted_label?: number | null;
  other_predicted_name?: string | null;
  other_max_probability?: number | null;
  other_top2_margin?: number | null;
  other_latency_ms?: number | null;
  other_correct?: boolean | null;
  true_label?: number | null;
  true_species?: string | null;
  photo_file?: string | null;
  classify_request_id?: string | null;
};

// A record that was not sent is dropped for good; the reason is for the UI to show.
export type ScanRecordResult =
  | { sent: true; id: string }
  | { sent: false; reason: string; failure: OffloadFailure };

function dropped(failure: OffloadFailure): ScanRecordResult {
  return { sent: false, reason: failure.message, failure };
}

// Never throws: the caller reports sent or dropped and the scan itself is unaffected.
export async function postScanRecord(record: ScanRecord): Promise<ScanRecordResult> {
  try {
    // Plain JSON, unlike /classify's raw JPEG body; the difference is deliberate.
    const sent = await request('/scans', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(record),
    });
    if (!sent.ok) return dropped(sent.failure);
    const body: unknown = await sent.value.response.json();
    const id = (body as { id?: unknown } | null)?.id;
    if (typeof id !== 'string') {
      return dropped({ kind: 'invalid-response', message: 'Unexpected /scans response shape' });
    }
    return { sent: true, id };
  } catch (error) {
    return dropped({ kind: 'invalid-response', message: `Bad /scans response: ${String(error)}` });
  }
}
