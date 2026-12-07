import { useCallback, useEffect, useRef, useState } from 'react';
import { AppState } from 'react-native';
import { checkHealth, lastRequestAtMs } from '../services/offloadClient';
import {
  appendSample,
  EMPTY_HISTORY,
  estimateOffloadLatency,
  type LatencySample,
  type SampleHistory,
  type NetworkEstimate,
} from '../services/networkEstimate';
import { parseRoundTripModel, type RoundTripModel } from '../services/roundTripModel';
import {
  DEFAULT_PROBE_ALLOWANCE_MS,
  DEFAULT_PROBE_INTERVAL_MS,
  readRouterConfig,
  type RouterConfig,
} from '../services/routerConfig';

// Settings' reference photo size, used when the estimate is shown with no photo in hand.
export const REFERENCE_UPLOAD_BYTES = 200_000;

export type ModelStatus = { status: 'fitted'; fitScans: number } | { status: 'fallback'; reason: string };

// Loaded once at module load; a bad asset becomes a fallback reason, never a crash.
const PARSED_MODEL = parseRoundTripModel(require('../assets/models/round-trip-model.json'));
const MODEL: RoundTripModel | null = PARSED_MODEL.model;
const MODEL_STATUS: ModelStatus =
  MODEL === null
    ? { status: 'fallback', reason: PARSED_MODEL.reason ?? 'Model unavailable' }
    : { status: 'fitted', fitScans: MODEL.fitScans };

export interface UseNetworkMonitor extends NetworkEstimate {
  // Contribute the measured round trip of an offload that actually completed.
  recordOffload: (latencyMs: number) => void;
  // Contribute a successful /health round trip; stays a probe so the allowance still applies.
  recordProbe: (latencyMs: number) => void;
  // Re-derives the estimate against the clock now, so the age is truthful right before a scan.
  // Synchronous on purpose: a routing decision must never wait on a measurement.
  // payloadBytes is the upload about to be sent; null means the reference size.
  getEstimate: (payloadBytes: number | null) => NetworkEstimate;
  modelStatus: ModelStatus;
}

// Refreshing is this hook's job alone; nothing here is awaited by a routing decision.
// Probes hit GET /health only: it never runs the model, so it cannot warm the server it measures.
export function useNetworkMonitor(): UseNetworkMonitor {
  const historyRef = useRef<SampleHistory>(EMPTY_HISTORY);
  const configRef = useRef<RouterConfig>({
    probeIntervalMs: DEFAULT_PROBE_INTERVAL_MS,
    probeAllowanceMs: DEFAULT_PROBE_ALLOWANCE_MS,
  });
  const mounted = useRef(true);
  // Bumped on each new sample so the exposed values re-render.
  const [, setVersion] = useState(0);

  const addSample = useCallback((sample: LatencySample): void => {
    historyRef.current = appendSample(historyRef.current, sample);
    if (mounted.current) setVersion((v) => v + 1);
  }, []);

  const getEstimate = useCallback((payloadBytes: number | null): NetworkEstimate => {
    const { probeIntervalMs, probeAllowanceMs } = configRef.current;
    return estimateOffloadLatency(
      historyRef.current,
      performance.now(),
      probeIntervalMs,
      probeAllowanceMs,
      {
        payloadBytes: payloadBytes ?? REFERENCE_UPLOAD_BYTES,
        lastRequestAtMs: lastRequestAtMs(),
        model: MODEL,
      },
    );
  }, []);

  const recordOffload = useCallback(
    (latencyMs: number): void => {
      addSample({ kind: 'offload', latencyMs, takenAtMs: performance.now() });
    },
    [addSample],
  );

  const recordProbe = useCallback(
    (latencyMs: number): void => {
      addSample({ kind: 'probe', latencyMs, takenAtMs: performance.now() });
    },
    [addSample],
  );

  useEffect(() => {
    mounted.current = true;
    let timer: ReturnType<typeof setInterval> | null = null;

    const probe = async (): Promise<void> => {
      try {
        const result = await checkHealth();
        // Unreachable is a normal state: no sample is added and nothing is thrown.
        if (result.ok && mounted.current) {
          addSample({
            kind: 'probe',
            latencyMs: result.value.roundTripMs,
            takenAtMs: performance.now(),
          });
        }
      } catch (error) {
        // checkHealth should not throw; a bug here must not kill the monitor.
        console.warn('Network probe failed unexpectedly', error);
      }
    };

    const stop = (): void => {
      if (timer !== null) {
        clearInterval(timer);
        timer = null;
      }
    };

    const start = (): void => {
      if (timer !== null || !mounted.current) return;
      void probe();
      timer = setInterval(() => void probe(), configRef.current.probeIntervalMs);
    };

    let subscription: { remove: () => void } | null = null;

    // The listener is registered only after the config settles, so a running timer can never
    // hold a period older than the loaded config.
    void (async () => {
      try {
        configRef.current = (await readRouterConfig()).config;
      } catch (error) {
        console.warn('Router config read failed, using default', error);
      }
      if (!mounted.current) return;
      subscription = AppState.addEventListener('change', (state) => {
        if (state === 'active') start();
        else stop();
      });
      if (AppState.currentState === 'active') start();
    })();

    return () => {
      mounted.current = false;
      stop();
      subscription?.remove();
    };
  }, [addSample]);

  return {
    ...getEstimate(null),
    recordOffload,
    recordProbe,
    getEstimate,
    modelStatus: MODEL_STATUS,
  };
}
