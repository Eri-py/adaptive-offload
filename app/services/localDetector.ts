import { loadTensorflowModel, type TfliteModel } from 'react-native-fast-tflite';
import { decodeImage } from './decodeImage';
import { classNames, inputSize } from './detectionConfig';
import { buildInputTensor, letterboxPads } from './letterbox';
import { imageScore, postprocess, type Detection } from './postprocess';

const INPUT_CHANNELS = 3;
const BOX_VALUES = 4;
const STRIDES = [8, 16, 32];

// YOLOv8 head shape [rows, anchors], derived from detection.json so a mismatched model fails loudly.
const HEAD_ROWS = BOX_VALUES + classNames.length;
const HEAD_ANCHORS = STRIDES.reduce((sum, stride) => sum + (inputSize / stride) ** 2, 0);

export type LocalDetection = {
  detections: Detection[];
  score: number;
  // Decode plus buildInputTensor; excludes the one-time model load.
  decodeMs: number;
  modelMs: number;
  postprocessMs: number;
};

// Metro needs a literal require() path.
const MODEL_SOURCE: number = require('../assets/models/yolov8n.tflite');

// Shared promise so concurrent first scans cannot load the model twice.
let modelPromise: Promise<TfliteModel> | null = null;

function loadModelOnce(): Promise<TfliteModel> {
  if (modelPromise == null) {
    modelPromise = initModel().catch((err: unknown) => {
      // Drop the cached failure so a later scan can retry instead of failing forever.
      modelPromise = null;
      throw err;
    });
  }
  return modelPromise;
}

async function initModel(): Promise<TfliteModel> {
  const model = await loadTensorflowModel(MODEL_SOURCE, ['core-ml']);
  // Discarded warmup so Core ML compile / weight packing stays out of timed runs.
  const warmup = new Float32Array(INPUT_CHANNELS * inputSize * inputSize);
  await model.run([warmup.buffer as ArrayBuffer]);
  return model;
}

export type PreloadStatus = { ok: true } | { ok: false; error: string };

// Starts (or joins) the shared load+warmup; resolves with a status and never rejects.
export async function preloadDetector(): Promise<PreloadStatus> {
  try {
    await loadModelOnce();
    return { ok: true };
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    return { ok: false, error: `On-device model preload failed: ${message}` };
  }
}

/** Runs YOLOv8n on prepared 640-long-side JPEG bytes. */
export async function detectOnPhone(bytes: Uint8Array): Promise<LocalDetection> {
  try {
    const model = await loadModelOnce();

    const decodeStart = performance.now();
    const { rgba, width, height } = decodeImage(bytes);
    const tensor = buildInputTensor(rgba, width, height);
    const decodeMs = performance.now() - decodeStart;

    const modelStart = performance.now();
    // Cast is safe: freshly allocated, never a SharedArrayBuffer.
    const outputs = await model.run([tensor.buffer as ArrayBuffer]);
    const modelMs = performance.now() - modelStart;

    const postStart = performance.now();
    if (outputs.length === 0) {
      throw new Error('model returned no outputs');
    }
    const raw = new Float32Array(outputs[0]);
    if (raw.length !== HEAD_ROWS * HEAD_ANCHORS) {
      throw new Error(`expected ${HEAD_ROWS * HEAD_ANCHORS} output values, got ${raw.length}`);
    }
    const detections = postprocess(raw, width, height, letterboxPads(width, height));
    const score = imageScore(detections);
    const postprocessMs = performance.now() - postStart;

    return { detections, score, decodeMs, modelMs, postprocessMs };
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    throw new Error(`On-device detection failed: ${message}`);
  }
}
