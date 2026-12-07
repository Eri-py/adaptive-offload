import type { ReactElement } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import type { Detection } from '../services/postprocess';
import { cameraPalette, tabularNums, type } from '../theme/tokens';

export interface DetectionBoxesProps {
  detections: readonly Detection[];
  // Size of the prepared image the boxes are measured in.
  sourceWidth: number;
  sourceHeight: number;
  // Size the image is drawn at on screen.
  displayWidth: number;
  displayHeight: number;
}

// A label that would poke above the frame is tucked inside the box's top edge instead.
const LABEL_HEIGHT = 22;

// Boxes sit on the photo at the class colour; labels go above the top edge so they never cover
// what was found.
export default function DetectionBoxes({
  detections,
  sourceWidth,
  sourceHeight,
  displayWidth,
  displayHeight,
}: DetectionBoxesProps): ReactElement {
  const scaleX = displayWidth / sourceWidth;
  const scaleY = displayHeight / sourceHeight;
  return (
    <View style={{ width: displayWidth, height: displayHeight }} pointerEvents="none">
      {detections.map((d, index) => {
        const [x1, y1, x2, y2] = d.box;
        const top = y1 * scaleY;
        const color = cameraPalette.boxes[d.classIndex % cameraPalette.boxes.length];
        return (
          <View
            // Detections have no id; order is stable for one result.
            key={`${index}-${d.className}`}
            style={[
              styles.box,
              {
                left: x1 * scaleX,
                top,
                width: Math.max(0, (x2 - x1) * scaleX),
                height: Math.max(0, (y2 - y1) * scaleY),
                borderColor: color,
              },
            ]}
          >
            <Text
              style={[
                styles.label,
                { backgroundColor: color },
                top < LABEL_HEIGHT ? styles.labelInside : styles.labelAbove,
              ]}
              numberOfLines={1}
            >
              {`${d.className} ${d.confidence.toFixed(2)}`}
            </Text>
          </View>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  box: { position: 'absolute', borderWidth: 2, borderRadius: 4 },
  label: {
    ...tabularNums,
    position: 'absolute',
    left: -2,
    overflow: 'hidden',
    paddingHorizontal: 6,
    paddingVertical: 2,
    borderRadius: 4,
    fontSize: 12,
    fontWeight: '600',
    letterSpacing: type.caption2.letterSpacing,
    color: cameraPalette.white,
  },
  labelAbove: { bottom: '100%', marginBottom: 2 },
  labelInside: { top: 2 },
});
