import { useCallback, useEffect, useState } from 'react';
import { readRouterConfig, writeRouterConfig } from '../services/routerConfig';
import { readServerUrl, writeServerUrl } from '../services/serverConfig';

export type UseServerSettings = {
  addressDraft: string;
  setAddressDraft: (value: string) => void;
  // Outcome of the last save, or why the saved address could not be read.
  addressMessage: string | null;
  usingDefault: boolean;
  saveAddress: () => Promise<void>;
  intervalDraft: string;
  setIntervalDraft: (value: string) => void;
  allowanceDraft: string;
  setAllowanceDraft: (value: string) => void;
  routerMessage: string | null;
  saveRouter: () => Promise<void>;
};

// The editable server address and probe settings. `onAddressSaved` re-runs the health check.
export function useServerSettings(onAddressSaved: () => Promise<void>): UseServerSettings {
  const [addressDraft, setAddressDraft] = useState('');
  const [addressMessage, setAddressMessage] = useState<string | null>(null);
  const [usingDefault, setUsingDefault] = useState(false);
  const [intervalDraft, setIntervalDraft] = useState('');
  const [allowanceDraft, setAllowanceDraft] = useState('');
  const [routerMessage, setRouterMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    readServerUrl()
      .then((result) => {
        if (!active) return;
        setAddressDraft(result.url);
        setUsingDefault(result.usedDefault);
      })
      .catch((error: unknown) => {
        if (active) setAddressMessage(`Could not read the saved address: ${String(error)}`);
      });
    readRouterConfig()
      .then(({ config }) => {
        if (!active) return;
        setIntervalDraft(String(config.probeIntervalMs));
        setAllowanceDraft(String(config.probeAllowanceMs));
      })
      .catch((error: unknown) => {
        if (active) setRouterMessage(`Could not read the saved probe settings: ${String(error)}`);
      });
    return () => {
      active = false;
    };
  }, []);

  const saveAddress = useCallback(async (): Promise<void> => {
    try {
      await writeServerUrl(addressDraft);
      setAddressMessage('Saved.');
      setUsingDefault(false);
      await onAddressSaved();
    } catch (error) {
      setAddressMessage(error instanceof Error ? error.message : String(error));
    }
  }, [addressDraft, onAddressSaved]);

  const saveRouter = useCallback(async (): Promise<void> => {
    try {
      await writeRouterConfig({
        probeIntervalMs: Number(intervalDraft),
        probeAllowanceMs: Number(allowanceDraft),
      });
      setRouterMessage('Saved. Takes effect the next time the app launches.');
    } catch (error) {
      setRouterMessage(error instanceof Error ? error.message : String(error));
    }
  }, [intervalDraft, allowanceDraft]);

  return {
    addressDraft,
    setAddressDraft,
    addressMessage,
    usingDefault,
    saveAddress,
    intervalDraft,
    setIntervalDraft,
    allowanceDraft,
    setAllowanceDraft,
    routerMessage,
    saveRouter,
  };
}
