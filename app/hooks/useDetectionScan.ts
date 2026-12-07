import { useCallback, useEffect, useRef, useState } from 'react';
import type { ScanResult } from '../services/calibrationRun';
import { runCascadeScan } from '../services/cascadeScan';
import type { CascadeDeps } from '../services/cascadeScan';
import { threshold } from '../services/detectionConfig';
import { postDetectionScan } from '../services/detectionScanClient';
import { buildDetectionScanRecord } from '../services/detectionScanRecord';
import type { ScanOutcome } from '../services/detectionScanRecord';
import { detectOnPhone, preloadDetector } from '../services/localDetector';
import type { NetworkEstimate } from '../services/networkEstimate';
import { detectImage } from '../services/offloadClient';
import type { ChosenPhoto } from '../services/pickPhoto';
import type { Detection } from '../services/postprocess';
import { preparePhoto } from '../services/preparePhoto';
import { recordCompletedScan } from '../services/recordCompletedScan';
import type { RecordStatus } from '../services/recordCompletedScan';

export type DetectionPhase = 'idle' | 'preparing' | 'running' | 'answered' | 'failed';

export type { RecordStatus };

// Size of the prepared image; the frozen frame is drawn from `photo.uri` at this aspect.
export type PreparedInfo = { width: number; height: number; byteCount: number };

export type DetectionScanState = {
  phase: DetectionPhase;
  photo: ChosenPhoto | null;
  prepared: PreparedInfo | null;
  // The detections the user is shown; set at the answer, null before.
  shown: Detection[] | null;
  // Set once the whole scan (including the other path) is complete.
  outcome: ScanOutcome | null;
  // Why the scan produced no answer (prepare or phone failure); phase is 'failed'.
  error: string | null;
  record: RecordStatus;
};

export type ScanRunOptions = { budgetMs: number | null; recordOtherPath: boolean };

export type UseDetectionScan = DetectionScanState & {
  // Resolves with the finished scan (or why there was none) once it is recorded.
  startScan: (photo: ChosenPhoto, options: ScanRunOptions) => Promise<ScanResult>;
  reset: () => void;
  // Why the on-device model failed to load, or null; visible before the first scan.
  modelError: string | null;
};

export type UseDetectionScanInputs = {
  getEstimate: (payloadBytes: number | null) => NetworkEstimate;
  recordOffload: (roundTripMs: number) => void;
  // Called once with each completed outcome (the session collects them).
  onOutcome: (outcome: ScanOutcome) => void;
};

const INITIAL: DetectionScanState = {
  phase: 'idle',
  photo: null,
  prepared: null,
  shown: null,
  outcome: null,
  error: null,
  record: { status: 'idle' },
};

const SUPERSEDED = 'The scan was dismissed before it finished';

// Lets React commit and the screen paint before a blocking step (on-device decode blocks JS).
function afterPaint(): Promise<void> {
  return new Promise((resolve) => {
    requestAnimationFrame(() => setTimeout(resolve, 0));
  });
}

export function useDetectionScan({
  getEstimate,
  recordOffload,
  onOutcome,
}: UseDetectionScanInputs): UseDetectionScan {
  const [state, setState] = useState<DetectionScanState>(INITIAL);
  const [modelError, setModelError] = useState<string | null>(null);
  // Bumped per scan and on reset so a stale scan cannot overwrite a newer one.
  const scanId = useRef(0);

  useEffect(() => {
    let active = true;
    preloadDetector()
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
    async (photo: ChosenPhoto, options: ScanRunOptions): Promise<ScanResult> => {
      scanId.current += 1;
      const id = scanId.current;
      const patch = (next: Partial<DetectionScanState>): void => {
        if (scanId.current === id) setState((prev) => ({ ...prev, ...next }));
      };

      setState({ ...INITIAL, phase: 'preparing', photo });

      let prepared;
      try {
        prepared = await preparePhoto(photo.uri, photo.sample);
      } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        patch({ phase: 'failed', error: message });
        return { ok: false, error: message };
      }
      patch({
        phase: 'running',
        prepared: { width: prepared.width, height: prepared.height, byteCount: prepared.byteCount },
      });
      // The on-device run blocks JS, so let the running state paint first (outside the timed run).
      await afterPaint();
      if (scanId.current !== id) return { ok: false, error: SUPERSEDED };

      const deps: CascadeDeps = {
        detectOnPhone,
        detectOnServer: (bytes) => detectImage(bytes),
        getEstimate,
        recordOffload,
        now: () => performance.now(),
        onAnswer: (answer) => patch({ phase: 'answered', shown: answer.detections }),
      };
      const result = await runCascadeScan(photo, prepared, { ...options, threshold }, deps);
      if (!result.ok) {
        patch({ phase: 'failed', error: result.error });
        return { ok: false, error: result.error };
      }
      // The scan is recorded even if the user dismissed it while it finished; only UI state is
      // guarded by the scan id (patch ignores stale ids).
      if (scanId.current === id) setModelError(null);
      patch({ outcome: result.outcome, record: { status: 'sending' } });
      // Sent last, after the answer is on screen, so recording never lengthens the scan.
      // A failure is shown as a device-side note; nothing retries and nothing blocks the next scan.
      const record = await recordCompletedScan(result.outcome, {
        // Calibration scans are recorded but never join the in-app session summary.
        onOutcome: (scanned) => {
          if (scanned.photoSource !== 'calibration') onOutcome(scanned);
        },
        post: (outcome) => postDetectionScan(buildDetectionScanRecord(outcome)),
        beforePost: afterPaint,
      });
      patch({ record });
      return { ok: true, outcome: result.outcome, record };
    },
    [getEstimate, recordOffload, onOutcome],
  );

  return { ...state, modelError, startScan, reset };
}
