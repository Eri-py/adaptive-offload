// Import only Skia's core, not the package root: the root also loads Skia's video helpers, which
// call react-native-reanimated at load time and throw "react-native-reanimated is not installed!"
// (it isn't, and the app doesn't need it). NativeSetup must run first: it installs the JSI
// bindings that the core reads from global.SkiaApi.
import '@shopify/react-native-skia/lib/module/skia/NativeSetup';
import { AlphaType, ColorType, Skia } from '@shopify/react-native-skia/lib/module/skia';

export type DecodedImage = {
  rgba: Uint8Array;
  width: number;
  height: number;
};

/** Decodes encoded image bytes to unpremultiplied RGBA_8888 pixels; throws on any failure. */
export function decodeImage(bytes: Uint8Array): DecodedImage {
  try {
    const data = Skia.Data.fromBytes(bytes);
    const image = Skia.Image.MakeImageFromEncoded(data);
    if (image == null) {
      throw new Error('Skia could not decode the image');
    }
    const width = image.width();
    const height = image.height();
    const pixels = image.readPixels(0, 0, {
      width,
      height,
      colorType: ColorType.RGBA_8888,
      alphaType: AlphaType.Unpremul,
    });
    if (!(pixels instanceof Uint8Array)) {
      throw new Error('Skia returned no RGBA pixels');
    }
    return { rgba: pixels, width, height };
  } catch (error) {
    throw new Error(
      `Could not decode image: ${error instanceof Error ? error.message : String(error)}`,
    );
  }
}
