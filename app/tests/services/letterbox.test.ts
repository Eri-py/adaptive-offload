import { buildInputTensor, letterboxPads } from '../../services/letterbox';
import { inputSize, padValue } from '../../services/detectionConfig';
import reference from '../fixtures/detection-reference.json';

describe('letterboxPads', () => {
  it.each(reference.map((entry) => [entry.file, entry]))(
    'matches the reference for %s',
    (_, entry) => {
      expect(letterboxPads(entry.width, entry.height)).toEqual(entry.pads);
    },
  );

  it('puts the extra pixel of an odd pad on the bottom and right', () => {
    expect(letterboxPads(640, 479)).toEqual({
      top: 80,
      bottom: 81,
      left: 0,
      right: 0,
    });
  });
});

describe('buildInputTensor', () => {
  it('lays a 2x1 image out in NCHW order with the pad fill around it', () => {
    // Shrink the notion of the canvas only through the real inputSize: use a full-width row.
    const width = inputSize;
    const height = 1;
    const rgba = new Uint8Array(width * height * 4);
    rgba.set([255, 0, 51, 255], 0);
    rgba.set([0, 255, 102, 255], 4);

    const tensor = buildInputTensor(rgba, width, height);
    const plane = inputSize * inputSize;
    const row = letterboxPads(width, height).top * inputSize;

    expect(tensor).toHaveLength(3 * plane);
    expect(tensor[row]).toBe(1);
    expect(tensor[plane + row]).toBe(0);
    expect(tensor[2 * plane + row]).toBeCloseTo(51 / 255, 6);
    expect(tensor[row + 1]).toBe(0);
    expect(tensor[plane + row + 1]).toBe(1);
    expect(tensor[2 * plane + row + 1]).toBeCloseTo(102 / 255, 6);
    expect(tensor[0]).toBeCloseTo(padValue / 255, 6);
    expect(tensor[3 * plane - 1]).toBeCloseTo(padValue / 255, 6);
  });

  it('rejects an image whose long side is not the input size', () => {
    expect(() => buildInputTensor(new Uint8Array(4), 1, 1)).toThrow(/long side/);
  });
});
