import type { DetectionScanRecord } from './detectionScanRecord';
import { request } from './offloadClient';
import type { OffloadFailure } from './offloadClient';

// A record that was not sent is dropped for good; the reason is for the UI to show.
export type DetectionScanResult =
  { sent: true; id: string } | { sent: false; reason: string; failure: OffloadFailure };

function dropped(failure: OffloadFailure): DetectionScanResult {
  return { sent: false, reason: failure.message, failure };
}

// Never throws: the caller reports sent or dropped and the scan itself is unaffected.
export async function postDetectionScan(record: DetectionScanRecord): Promise<DetectionScanResult> {
  try {
    const sent = await request('/detection-scans', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(record),
    });
    if (!sent.ok) return dropped(sent.failure);
    const body: unknown = await sent.value.response.json();
    const id = (body as { id?: unknown } | null)?.id;
    if (typeof id !== 'string') {
      return dropped({
        kind: 'invalid-response',
        message: 'Unexpected /detection-scans response shape',
      });
    }
    return { sent: true, id };
  } catch (error) {
    return dropped({
      kind: 'invalid-response',
      message: `Bad /detection-scans response: ${String(error)}`,
    });
  }
}
