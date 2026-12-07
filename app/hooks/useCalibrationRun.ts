import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { activateKeepAwakeAsync, deactivateKeepAwake } from 'expo-keep-awake';
import { discardCalibrationPhoto, fetchCalibrationPhoto } from '../services/calibrationClient';
import { runCalibration } from '../services/calibrationRun';
import type { CalibrationEnd, CalibrationState, ScanResult } from '../services/calibrationRun';
import type { ChosenPhoto } from '../services/pickPhoto';
import type { ScanRunOptions } from './useDetectionScan';

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

const KEEP_AWAKE_TAG = 'calibration-run';

// Calibration measures real round trips: no budget forces the server, and both paths are timed.
const CALIBRATION_SCAN: ScanRunOptions = { budgetMs: null, recordOtherPath: true };

export type CalibrationRunView = {
  state: CalibrationState;
  // Null while the run is going.
  end: CalibrationEnd | null;
  lastFailure: string | null;
  // A problem outside the scans (for example the screen could not be kept awake), else null.
  warning: string | null;
};

export type UseCalibrationRun = {
  // Null when no run exists; a finished run stays until dismissed.
  run: CalibrationRunView | null;
  start: (length: number) => void;
  stop: () => void;
  dismiss: () => void;
};

export type UseCalibrationRunInputs = {
  startScan: (photo: ChosenPhoto, options: ScanRunOptions) => Promise<ScanResult>;
};

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export function useCalibrationRun({ startScan }: UseCalibrationRunInputs): UseCalibrationRun {
  const [run, setRun] = useState<Omit<CalibrationRunView, 'warning'> | null>(null);
  const [warning, setWarning] = useState<string | null>(null);
  const latestState = useRef<CalibrationState | null>(null);
  const stopped = useRef(false);
  const running = useRef(false);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      stopped.current = true;
      deactivateKeepAwake(KEEP_AWAKE_TAG);
    };
  }, []);

  const start = useCallback(
    (length: number): void => {
      if (running.current) return;
      running.current = true;
      stopped.current = false;
      latestState.current = null;
      setWarning(null);
      activateKeepAwakeAsync(KEEP_AWAKE_TAG).catch((error: unknown) => {
        if (mounted.current) {
          setWarning(`The screen may sleep during the run: ${errorMessage(error)}`);
        }
      });
      runCalibration(length, {
        fetchImage: fetchCalibrationPhoto,
        wait,
        random: Math.random,
        scan: async (photo) => {
          try {
            return await startScan(photo, CALIBRATION_SCAN);
          } finally {
            discardCalibrationPhoto(photo);
          }
        },
        isStopped: () => stopped.current,
        onProgress: (state) => {
          latestState.current = state;
          if (mounted.current) setRun({ state, end: null, lastFailure: null });
        },
      })
        .then((result) => {
          if (mounted.current) setRun(result);
        })
        .catch((error: unknown) => {
          // A thrown run still ends in a visible stopped state, never a stuck running screen.
          const state = latestState.current;
          if (mounted.current && state !== null) {
            setRun({
              state: { ...state, endedAt: Date.now() },
              end: 'stopped_failures',
              lastFailure: errorMessage(error),
            });
          }
        })
        .finally(() => {
          running.current = false;
          deactivateKeepAwake(KEEP_AWAKE_TAG);
        });
    },
    [startScan],
  );

  const stop = useCallback((): void => {
    stopped.current = true;
  }, []);

  const dismiss = useCallback((): void => setRun(null), []);

  const view = useMemo(() => (run === null ? null : { ...run, warning }), [run, warning]);

  return { run: view, start, stop, dismiss };
}
