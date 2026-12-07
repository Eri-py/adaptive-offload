import { useEffect, useState } from 'react';
import { COCO_SAMPLES, resolveSampleUri } from '../services/cocoSamples';

// Local file URIs of the bundled samples, keyed by file name, resolved once when first needed.
export function useSampleUris(enabled: boolean): Readonly<Record<string, string>> {
  const [uris, setUris] = useState<Readonly<Record<string, string>>>({});

  useEffect(() => {
    if (!enabled || Object.keys(uris).length > 0) return;
    let active = true;
    Promise.all(
      COCO_SAMPLES.map(async (sample) => [sample.file, await resolveSampleUri(sample)] as const),
    )
      .then((pairs) => {
        if (active) setUris(Object.fromEntries(pairs));
      })
      .catch((error: unknown) => {
        console.warn('Sample thumbnails unavailable', error);
      });
    return () => {
      active = false;
    };
  }, [enabled, uris]);

  return uris;
}
