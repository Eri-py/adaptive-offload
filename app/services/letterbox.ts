import { inputSize, padValue } from './detectionConfig';

export type Pads = { top: number; bottom: number; left: number; right: number };

const CHANNELS = 3;
const RGBA_STRIDE = 4;
const MAX_VALUE = 255;
// Same offset ultralytics' LetterBox uses to split an odd pad between the two sides.
const PAD_SPLIT_BIAS = 0.1;

// Math.round(-0.1) is -0; adding 0 normalises it so equality checks see a plain 0.
const splitPad = (pad: number, bias: number): number => Math.round(pad / 2 + bias) + 0;

/** The pads LetterBox adds to a width x height image whose long side is already inputSize (gain 1). */
export function letterboxPads(width: number, height: number): Pads {
  const padWidth = inputSize - width;
  const padHeight = inputSize - height;
  return {
    top: splitPad(padHeight, -PAD_SPLIT_BIAS),
    bottom: splitPad(padHeight, PAD_SPLIT_BIAS),
    left: splitPad(padWidth, -PAD_SPLIT_BIAS),
    right: splitPad(padWidth, PAD_SPLIT_BIAS),
  };
}

/** RGBA pixels to a letterboxed NCHW float tensor in [0, 1], padded with padValue/255. */
export function buildInputTensor(
  rgba: ArrayLike<number>,
  width: number,
  height: number,
): Float32Array {
  if (Math.max(width, height) !== inputSize) {
    throw new Error(
      `Image long side must be ${inputSize}, got ${width}x${height}; resize before letterboxing`,
    );
  }
  const plane = inputSize * inputSize;
  const tensor = new Float32Array(CHANNELS * plane).fill(padValue / MAX_VALUE);
  const { top, left } = letterboxPads(width, height);
  for (let y = 0; y < height; y++) {
    let source = y * width * RGBA_STRIDE;
    let target = (y + top) * inputSize + left;
    for (let x = 0; x < width; x++) {
      tensor[target] = rgba[source] / MAX_VALUE;
      tensor[plane + target] = rgba[source + 1] / MAX_VALUE;
      tensor[2 * plane + target] = rgba[source + 2] / MAX_VALUE;
      source += RGBA_STRIDE;
      target++;
    }
  }
  return tensor;
}
