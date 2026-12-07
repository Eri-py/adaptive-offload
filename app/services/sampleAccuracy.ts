import type { Detection } from './postprocess';

export type GroundTruthBox = {
  class_name: string;
  box: [number, number, number, number];
};

const MATCH_IOU = 0.5;

function iou(a: readonly number[], b: readonly number[]): number {
  const width = Math.min(a[2], b[2]) - Math.max(a[0], b[0]);
  const height = Math.min(a[3], b[3]) - Math.max(a[1], b[1]);
  if (width <= 0 || height <= 0) return 0;
  const intersection = width * height;
  const areaA = (a[2] - a[0]) * (a[3] - a[1]);
  const areaB = (b[2] - b[0]) * (b[3] - b[1]);
  return intersection / (areaA + areaB - intersection);
}

/** Ground-truth boxes matched by a same-class detection with IoU >= 0.5, out of all of them. */
export function countFound(
  detections: readonly Detection[],
  groundTruth: readonly GroundTruthBox[],
): { found: number; known: number } {
  const found = groundTruth.filter((truth) =>
    detections.some((d) => d.className === truth.class_name && iou(d.box, truth.box) >= MATCH_IOU),
  ).length;
  return { found, known: groundTruth.length };
}
