import { File, Paths } from 'expo-file-system';
import type { CocoSample } from './cocoSamples';
import type { GroundTruthBox } from './sampleAccuracy';
import { request } from './offloadClient';
import type { ClientResult } from './offloadClient';
import type { ChosenPhoto } from './pickPhoto';

// One reused name: images are scanned one at a time, so a run never holds more than one file.
const CACHE_FILE_NAME = 'calibration.jpg';

type CalibrationEntry = {
  index: number;
  count: number;
  file: string;
  image_id: number;
  width: number;
  height: number;
  ground_truth: GroundTruthBox[];
};

function isEntry(value: unknown): value is CalibrationEntry {
  const v = value as Partial<CalibrationEntry> | null;
  return (
    !!v &&
    typeof v.file === 'string' &&
    typeof v.image_id === 'number' &&
    typeof v.width === 'number' &&
    typeof v.height === 'number' &&
    Array.isArray(v.ground_truth)
  );
}

/**
 * Fetches calibration image `index` and its JPEG from the server and saves the bytes untouched
 * in the cache. Both GETs go through the offload client so they count as requests for idle time.
 */
export async function fetchCalibrationPhoto(index: number): Promise<ClientResult<ChosenPhoto>> {
  const meta = await request(`/calibration/images/${index}`, { method: 'GET' });
  if (!meta.ok) return meta;
  let body: unknown;
  try {
    body = await meta.value.response.json();
  } catch (error) {
    return invalid(`Calibration entry was not JSON: ${String(error)}`);
  }
  if (!isEntry(body)) return invalid('Calibration entry has an unexpected shape');

  const jpeg = await request(`/calibration/images/${index}/jpeg`, { method: 'GET' });
  if (!jpeg.ok) return jpeg;
  try {
    const bytes = new Uint8Array(await jpeg.value.response.arrayBuffer());
    const file = new File(Paths.cache, CACHE_FILE_NAME);
    file.create({ overwrite: true });
    file.write(bytes);
    const sample: CocoSample = {
      file: body.file,
      imageId: body.image_id,
      width: body.width,
      height: body.height,
      groundTruth: body.ground_truth,
    };
    return { ok: true, value: { uri: file.uri, source: 'calibration', sample } };
  } catch (error) {
    return invalid(`Could not save the calibration image: ${String(error)}`);
  }
}

/** Deletes a scanned calibration image; a failed delete is harmless as the next fetch overwrites. */
export function discardCalibrationPhoto(photo: ChosenPhoto): void {
  try {
    const file = new File(photo.uri);
    if (file.exists) file.delete();
  } catch (error) {
    console.warn('Could not delete the calibration image', error);
  }
}

function invalid(message: string): ClientResult<ChosenPhoto> {
  return { ok: false, failure: { kind: 'invalid-response', message } };
}
