import detection from '../assets/models/detection.json';

// Validated at module load so a stale detection.json fails loudly instead of routing on NaN.
const { cascade } = detection as { cascade?: { threshold?: unknown; test?: unknown } };
if (typeof cascade?.threshold !== 'number' || !Number.isFinite(cascade.threshold)) {
  throw new Error('detection.json is missing cascade.threshold; rerun the cascade evaluate step');
}
if (typeof cascade.test !== 'object' || cascade.test === null) {
  throw new Error('detection.json is missing cascade.test; rerun the cascade evaluate step');
}

export const inputSize: number = detection.input_size;
export const padValue: number = detection.pad_value;
export const confThreshold: number = detection.conf_threshold;
export const iouThreshold: number = detection.iou_threshold;
export const maxDetections: number = detection.max_detections;
export const classNames: readonly string[] = detection.class_names;

export const threshold: number = cascade.threshold;
export const phoneGflops: number = detection.models.yolov8n.gflops;
export const serverGflops: number = detection.models.yolov8x.gflops;

// Accuracy given up by answering locally above the threshold, measured on the held-out test split.
export const testAccuracyGivenUp: { value: number; ciLow: number; ciHigh: number } = {
  value: detection.cascade.test.accuracy_given_up,
  ciLow: detection.cascade.test.ci_low,
  ciHigh: detection.cascade.test.ci_high,
};
