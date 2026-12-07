import { useCallback, useEffect, useRef, useState } from 'react';
import { activateKeepAwakeAsync, deactivateKeepAwake } from 'expo-keep-awake';
import { fetchCalibrationPhoto } from '../services/calibrationClient';
import { runCalibration } from '../services/calibrationRun';
import type { CalibrationEnd, CalibrationState, ScanResult } from '../services/calibrationRun';
import type { ChosenPhoto } from '../services/pickPhoto';
import type { ScanRunOptions } from './useDetectionScan';

const KEEP_AWAKE_TAG = 'calibration-run';

// Calibration measures real round trips: no budget forces the server, and both paths are timed.
const CALIBRATION_SCAN: ScanRunOptions = { budgetMs: null, recordOtherPath: true };

export type CalibrationRunView = {
  state: CalibrationState;
  // Null while the run is going.
  end: CalibrationEnd | null;
  lastFailure: string | null;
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

function waitOrAbort(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    const timer = setTimeout(resolve, ms);
    signal.addEventListener('abort', () => {
      clearTimeout(timer);
      resolve();
    });
  });
}

export function useCalibrationRun({ startScan }: UseCalibrationRunInputs): UseCalibrationRun {
  const [run, setRun] = useState<CalibrationRunView | null>(null);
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
      void activateKeepAwakeAsync(KEEP_AWAKE_TAG).catch(() => undefined);
      void runCalibration(length, {
        fetchImage: fetchCalibrationPhoto,
        wait: waitOrAbort,
        random: Math.random,
        scan: (photo) => startScan(photo, CALIBRATION_SCAN),
        isStopped: () => stopped.current,
        onProgress: (state) => {
          if (mounted.current) setRun({ state, end: null, lastFailure: null });
        },
      })
        .then((result) => {
          if (mounted.current) setRun(result);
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

  return { run, start, stop, dismiss };
}
