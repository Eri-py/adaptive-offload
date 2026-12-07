import { useCallback, useState } from 'react';
import type { ScanOutcome } from '../services/detectionScanRecord';

export type UseSession = {
  outcomes: readonly ScanOutcome[];
  add: (outcome: ScanOutcome) => void;
  reset: () => void;
};

// The outcomes of this app session, in scan order; the summary reads them.
export function useSession(): UseSession {
  const [outcomes, setOutcomes] = useState<readonly ScanOutcome[]>([]);
  const add = useCallback((outcome: ScanOutcome): void => {
    setOutcomes((prev) => [...prev, outcome]);
  }, []);
  const reset = useCallback((): void => setOutcomes([]), []);
  return { outcomes, add, reset };
}
