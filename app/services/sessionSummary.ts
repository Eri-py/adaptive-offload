import { serverGflops } from './detectionConfig';
import { phoneMsOf } from './detectionScanRecord';
import type { ScanOutcome } from './detectionScanRecord';

export type SessionSummary = {
  scanCount: number;
  // Share of scans whose shown answer was the phone's confident one; 0 for an empty session.
  phoneShare: number;
  // Scans that never asked the server (a failed escalation did ask, so it is not counted).
  serverCallsAvoided: number;
  // Calls avoided x the median measured server compute; null until a server run was measured.
  serverComputeSavedMs: number | null;
  split: { phone: number; server: number; kept: number };
  // Estimated round trips of the avoided calls that had an estimate.
  roundTripsSkippedMs: number;
  gflopsAvoided: number;
  photosNotUploaded: number;
  // Phone time spent on scans the server then answered.
  phoneTimeDiscardedMs: number;
  // Samples where both models ran: objects the server found that the shown answer did not.
  missed: { objects: number; known: number; samples: number };
};

export function median(values: readonly number[]): number | null {
  if (values.length === 0) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 1 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

function askedServer(outcome: ScanOutcome): boolean {
  return outcome.path === 'server' || outcome.reason === 'server_failed';
}

export function summarize(outcomes: readonly ScanOutcome[]): SessionSummary {
  const avoided = outcomes.filter((o) => !askedServer(o));
  const split = { phone: 0, server: 0, kept: 0 };
  let roundTripsSkippedMs = 0;
  let phoneTimeDiscardedMs = 0;
  const missed = { objects: 0, known: 0, samples: 0 };
  const computeTimes: number[] = [];

  for (const o of outcomes) {
    if (o.path === 'phone') split.phone += 1;
    else if (o.path === 'server') split.server += 1;
    else split.kept += 1;

    if (o.path === 'server') phoneTimeDiscardedMs += phoneMsOf(o.phone);
    if (o.server) computeTimes.push(o.server.computeMs);

    const { server } = o;
    if (o.known !== null && server && server.found !== null && o.phone.found !== null) {
      const shownFound = o.path === 'server' ? server.found : o.phone.found;
      missed.objects += Math.max(0, server.found - shownFound);
      missed.known += o.known;
      missed.samples += 1;
    }
  }
  for (const o of avoided) {
    if (o.predictedRoundTripMs !== null) roundTripsSkippedMs += o.predictedRoundTripMs;
  }

  const medianCompute = median(computeTimes);
  return {
    scanCount: outcomes.length,
    phoneShare: outcomes.length === 0 ? 0 : split.phone / outcomes.length,
    serverCallsAvoided: avoided.length,
    serverComputeSavedMs: medianCompute === null ? null : avoided.length * medianCompute,
    split,
    roundTripsSkippedMs,
    gflopsAvoided: avoided.length * serverGflops,
    photosNotUploaded: avoided.length,
    phoneTimeDiscardedMs,
    missed,
  };
}
