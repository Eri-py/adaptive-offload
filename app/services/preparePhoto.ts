import { File } from 'expo-file-system';
import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';
import { inputSize } from './detectionConfig';
import type { CocoSample } from './cocoSamples';

export const PREPARED_JPEG_QUALITY = 0.85;

export type PreparedPhoto = {
  bytes: Uint8Array;
  width: number;
  height: number;
  byteCount: number;
  prepareMs: number;
};

const isLongSide = (width: number, height: number): boolean =>
  Math.max(width, height) === inputSize;

/**
 * Brings a photo to a 640 long side. A bundled sample already at 640 keeps its bytes untouched;
 * anything else is resized (upright pixels) and saved as JPEG q0.85.
 */
export async function preparePhoto(uri: string, sample: CocoSample | null): Promise<PreparedPhoto> {
  const startedAt = performance.now();
  try {
    if (sample != null && isLongSide(sample.width, sample.height)) {
      const bytes = new Uint8Array(await new File(uri).arrayBuffer());
      return {
        bytes,
        width: sample.width,
        height: sample.height,
        byteCount: bytes.byteLength,
        prepareMs: performance.now() - startedAt,
      };
    }

    const source = await ImageManipulator.manipulate(uri).renderAsync();
    // Rendered size already reflects EXIF orientation, so this picks the upright long side.
    const resize = source.width >= source.height ? { width: inputSize } : { height: inputSize };
    const resized = await ImageManipulator.manipulate(source).resize(resize).renderAsync();
    const saved = await resized.saveAsync({
      format: SaveFormat.JPEG,
      compress: PREPARED_JPEG_QUALITY,
    });
    if (!isLongSide(saved.width, saved.height)) {
      throw new Error(
        `resized image is ${saved.width}x${saved.height}, long side must be ${inputSize}`,
      );
    }
    const bytes = new Uint8Array(await new File(saved.uri).arrayBuffer());
    return {
      bytes,
      width: saved.width,
      height: saved.height,
      byteCount: bytes.byteLength,
      prepareMs: performance.now() - startedAt,
    };
  } catch (error) {
    throw new Error(
      `Could not prepare photo: ${error instanceof Error ? error.message : String(error)}`,
    );
  }
}
