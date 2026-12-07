import { classNames, confThreshold, iouThreshold, maxDetections } from './detectionConfig';
import type { Pads } from './letterbox';

export type Detection = {
  classIndex: number;
  className: string;
  confidence: number;
  box: [number, number, number, number];
};

// ultralytics non_max_suppression defaults.
const MAX_NMS = 30000;
const BOX_VALUES = 4;

type Candidate = {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  confidence: number;
  classIndex: number;
};

/** Anchors whose best class score is strictly above confThreshold; the scan allocates only per hit. */
function collectCandidates(raw: Float32Array): Candidate[] {
  const numClasses = classNames.length;
  const anchors = raw.length / (BOX_VALUES + numClasses);
  const candidates: Candidate[] = [];
  for (let anchor = 0; anchor < anchors; anchor++) {
    let best = raw[BOX_VALUES * anchors + anchor];
    let bestClass = 0;
    for (let c = 1; c < numClasses; c++) {
      const score = raw[(BOX_VALUES + c) * anchors + anchor];
      if (score > best) {
        best = score;
        bestClass = c;
      }
    }
    if (best > confThreshold) {
      const cx = raw[anchor];
      const cy = raw[anchors + anchor];
      const halfW = raw[2 * anchors + anchor] / 2;
      const halfH = raw[3 * anchors + anchor] / 2;
      candidates.push({
        x1: cx - halfW,
        y1: cy - halfH,
        x2: cx + halfW,
        y2: cy + halfH,
        confidence: best,
        classIndex: bestClass,
      });
    }
  }
  return candidates;
}

/**
 * Class-aware NMS on candidates sorted by confidence; a box is dropped when IoU > iouThreshold.
 * ultralytics offsets boxes by class * MAX_WH so different classes never overlap; comparing only
 * same-class pairs is equivalent.
 */
function suppress(sorted: Candidate[]): Candidate[] {
  const areas = sorted.map((c) => (c.x2 - c.x1) * (c.y2 - c.y1));
  const removed = new Uint8Array(sorted.length);
  const kept: Candidate[] = [];
  for (let i = 0; i < sorted.length && kept.length < maxDetections; i++) {
    if (removed[i]) continue;
    const a = sorted[i];
    kept.push(a);
    for (let j = i + 1; j < sorted.length; j++) {
      if (removed[j] || sorted[j].classIndex !== a.classIndex) continue;
      const b = sorted[j];
      const width = Math.min(a.x2, b.x2) - Math.max(a.x1, b.x1);
      const height = Math.min(a.y2, b.y2) - Math.max(a.y1, b.y1);
      if (width <= 0 || height <= 0) continue;
      const intersection = width * height;
      if (intersection / (areas[i] + areas[j] - intersection) > iouThreshold) removed[j] = 1;
    }
  }
  return kept;
}

const clamp = (value: number, max: number): number => Math.min(Math.max(value, 0), max);

/**
 * Port of ultralytics non_max_suppression (default arguments) followed by scale_boxes for a
 * gain-1 letterbox. `raw` is the [84][8400] head output flattened row-major.
 */
export function postprocess(
  raw: Float32Array,
  width: number,
  height: number,
  pads: Pads,
): Detection[] {
  const candidates = collectCandidates(raw);
  // Array.prototype.sort is stable, so equal confidences keep anchor order.
  candidates.sort((a, b) => b.confidence - a.confidence);
  const kept = suppress(candidates.slice(0, MAX_NMS));
  return kept.map((c) => ({
    classIndex: c.classIndex,
    className: classNames[c.classIndex],
    confidence: c.confidence,
    box: [
      clamp(c.x1 - pads.left, width),
      clamp(c.y1 - pads.top, height),
      clamp(c.x2 - pads.left, width),
      clamp(c.y2 - pads.top, height),
    ],
  }));
}

/** Mean detection confidence, 0 when nothing was detected. */
export function imageScore(detections: readonly Detection[]): number {
  if (detections.length === 0) return 0;
  return detections.reduce((sum, d) => sum + d.confidence, 0) / detections.length;
}
