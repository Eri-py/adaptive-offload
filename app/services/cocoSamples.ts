import { Asset } from 'expo-asset';
import samplesJson from '../assets/coco-samples/samples.json';
import type { GroundTruthBox } from './sampleAccuracy';

export type CocoSample = {
  file: string;
  imageId: number;
  width: number;
  height: number;
  groundTruth: GroundTruthBox[];
};

type SampleRecord = {
  file: string;
  image_id: number;
  width: number;
  height: number;
  ground_truth: GroundTruthBox[];
};

// Metro needs literal require() paths. Keyed by filename so order cannot drift from samples.json.
const SAMPLE_MODULES: Record<string, number> = {
  '000000053505.jpg': require('../assets/coco-samples/000000053505.jpg'),
  '000000053624.jpg': require('../assets/coco-samples/000000053624.jpg'),
  '000000060363.jpg': require('../assets/coco-samples/000000060363.jpg'),
  '000000110972.jpg': require('../assets/coco-samples/000000110972.jpg'),
  '000000138979.jpg': require('../assets/coco-samples/000000138979.jpg'),
  '000000229747.jpg': require('../assets/coco-samples/000000229747.jpg'),
  '000000230008.jpg': require('../assets/coco-samples/000000230008.jpg'),
  '000000231097.jpg': require('../assets/coco-samples/000000231097.jpg'),
  '000000256868.jpg': require('../assets/coco-samples/000000256868.jpg'),
  '000000260925.jpg': require('../assets/coco-samples/000000260925.jpg'),
  '000000291619.jpg': require('../assets/coco-samples/000000291619.jpg'),
  '000000312278.jpg': require('../assets/coco-samples/000000312278.jpg'),
  '000000320743.jpg': require('../assets/coco-samples/000000320743.jpg'),
  '000000356261.jpg': require('../assets/coco-samples/000000356261.jpg'),
  '000000371042.jpg': require('../assets/coco-samples/000000371042.jpg'),
  '000000397639.jpg': require('../assets/coco-samples/000000397639.jpg'),
  '000000443498.jpg': require('../assets/coco-samples/000000443498.jpg'),
  '000000447169.jpg': require('../assets/coco-samples/000000447169.jpg'),
  '000000467848.jpg': require('../assets/coco-samples/000000467848.jpg'),
  '000000499031.jpg': require('../assets/coco-samples/000000499031.jpg'),
  '000000514979.jpg': require('../assets/coco-samples/000000514979.jpg'),
  '000000532575.jpg': require('../assets/coco-samples/000000532575.jpg'),
  '000000564127.jpg': require('../assets/coco-samples/000000564127.jpg'),
  '000000578093.jpg': require('../assets/coco-samples/000000578093.jpg'),
};

const RECORDS: SampleRecord[] = samplesJson as SampleRecord[];

// Runs at load: a regenerated samples.json with no matching require fails here, not mid-scan.
const missing = RECORDS.filter((record) => SAMPLE_MODULES[record.file] == null).map((r) => r.file);
if (missing.length > 0) {
  throw new Error(`samples.json entries with no bundled module: ${missing.join(', ')}`);
}

export const COCO_SAMPLES: readonly CocoSample[] = RECORDS.map((record) => ({
  file: record.file,
  imageId: record.image_id,
  width: record.width,
  height: record.height,
  groundTruth: record.ground_truth,
}));

/** Resolves a sample to a local file URI; throws if the asset cannot be materialised. */
export async function resolveSampleUri(sample: CocoSample): Promise<string> {
  try {
    const asset = Asset.fromModule(SAMPLE_MODULES[sample.file]);
    await asset.downloadAsync();
    if (asset.localUri == null) {
      throw new Error('no local file');
    }
    return asset.localUri;
  } catch (error) {
    throw new Error(
      `Could not load sample ${sample.file}: ${error instanceof Error ? error.message : String(error)}`,
    );
  }
}
