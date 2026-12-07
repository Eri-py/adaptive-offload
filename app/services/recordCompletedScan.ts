import type { DetectionScanResult } from './detectionScanClient';
import type { ScanOutcome } from './detectionScanRecord';

export type RecordStatus =
  | { status: 'idle' }
  | { status: 'sending' }
  | { status: 'sent'; id: string }
  | { status: 'dropped'; reason: string };

export type RecordCompletedDeps = {
  // Adds the outcome to the session.
  onOutcome: (outcome: ScanOutcome) => void;
  // Sends the outcome's record to the server.
  post: (outcome: ScanOutcome) => Promise<DetectionScanResult>;
  // Runs between the session add and the post (the hook lets the answer paint first).
  beforePost?: () => Promise<void>;
};

// The step after a scan completes: add it to the session, then post its record. It runs for
// every completed scan, even one the user dismissed or replaced while the other path was in
// flight, so the evaluation never loses a row. Never throws; a failed post is a 'dropped' status.
export async function recordCompletedScan(
  outcome: ScanOutcome,
  { onOutcome, post, beforePost }: RecordCompletedDeps,
): Promise<RecordStatus> {
  try {
    onOutcome(outcome);
  } catch (error) {
    console.warn('onOutcome failed', error);
  }
  try {
    await beforePost?.();
    const sent = await post(outcome);
    return sent.sent ? { status: 'sent', id: sent.id } : { status: 'dropped', reason: sent.reason };
  } catch (error) {
    return { status: 'dropped', reason: String(error) };
  }
}
