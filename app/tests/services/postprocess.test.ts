import { classNames } from '../../services/detectionConfig';
import { imageScore, postprocess } from '../../services/postprocess';
import reference from '../fixtures/detection-reference.json';

const ANCHORS = 8400;

function denseRaw(columns: { index: number; values: number[] }[]): Float32Array {
  const raw = new Float32Array((4 + classNames.length) * ANCHORS);
  for (const { index, values } of columns) {
    values.forEach((value, row) => {
      raw[row * ANCHORS + index] = value;
    });
  }
  return raw;
}

describe('postprocess', () => {
  it.each(reference.map((entry) => [entry.file, entry]))(
    'matches the reference for %s',
    (_, entry) => {
      const detections = postprocess(
        denseRaw(entry.columns),
        entry.width,
        entry.height,
        entry.pads,
      );

      expect(detections.map((d) => d.classIndex)).toEqual(
        entry.detections.map((d) => d.class_index),
      );
      expect(detections.map((d) => d.className)).toEqual(entry.detections.map((d) => d.class_name));
      detections.forEach((d, i) => {
        const expected = entry.detections[i];
        expect(Math.abs(d.confidence - expected.confidence)).toBeLessThan(1e-6);
        d.box.forEach((value, k) => {
          expect(Math.abs(value - expected.box[k])).toBeLessThan(1e-3);
        });
      });
      expect(Math.abs(imageScore(detections) - entry.image_score)).toBeLessThan(1e-6);
    },
  );

  it('returns nothing for an all-zero head output', () => {
    const raw = new Float32Array((4 + classNames.length) * ANCHORS);
    expect(postprocess(raw, 640, 480, { top: 80, bottom: 80, left: 0, right: 0 })).toEqual([]);
  });
});

describe('imageScore', () => {
  it('is 0 without detections', () => {
    expect(imageScore([])).toBe(0);
  });
});
