import type { ReactElement } from 'react';
import { Image, StyleSheet, View } from 'react-native';
import type { Detection } from '../services/postprocess';
import { cameraPalette } from '../theme/tokens';
import DetectionBoxes from './DetectionBoxes';

export interface FrozenFrameProps {
  photoUri: string;
  // Size of the prepared image, which sets the aspect and the boxes' coordinate space; null until
  // the photo has been prepared.
  prepared: { width: number; height: number } | null;
  detections: readonly Detection[] | null;
  // The area the photo may occupy; it is centred and never cropped.
  boundsWidth: number;
  boundsHeight: number;
}

function fitWithin(
  width: number,
  height: number,
  boundsWidth: number,
  boundsHeight: number,
): { width: number; height: number } {
  const scale = Math.min(boundsWidth / width, boundsHeight / height);
  return { width: width * scale, height: height * scale };
}

// The photo the scan ran on, held still, with the boxes drawn at the size it is displayed.
export default function FrozenFrame({
  photoUri,
  prepared,
  detections,
  boundsWidth,
  boundsHeight,
}: FrozenFrameProps): ReactElement {
  const size =
    prepared === null
      ? { width: boundsWidth, height: boundsHeight }
      : fitWithin(prepared.width, prepared.height, boundsWidth, boundsHeight);
  return (
    <View style={[styles.bounds, { width: boundsWidth, height: boundsHeight }]}>
      <View style={size}>
        <Image
          source={{ uri: photoUri }}
          style={StyleSheet.absoluteFill}
          resizeMode={prepared === null ? 'contain' : 'cover'}
          accessibilityLabel="The photo that was scanned"
        />
        {prepared !== null && detections !== null ? (
          <View style={StyleSheet.absoluteFill}>
            <DetectionBoxes
              detections={detections}
              sourceWidth={prepared.width}
              sourceHeight={prepared.height}
              displayWidth={size.width}
              displayHeight={size.height}
            />
          </View>
        ) : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  bounds: { alignItems: 'center', justifyContent: 'center', backgroundColor: cameraPalette.black },
});
