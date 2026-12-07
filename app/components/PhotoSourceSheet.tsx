import { useMemo, useState } from 'react';
import type { ReactElement } from 'react';
import { Image, Pressable, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { useSampleUris } from '../hooks/useSampleUris';
import { COCO_SAMPLES } from '../services/cocoSamples';
import type { CocoSample } from '../services/cocoSamples';
import { metrics, type } from '../theme/tokens';
import type { Palette } from '../theme/tokens';
import { useTheme } from '../theme/useTheme';
import GroupedSection from './GroupedSection';
import SegmentedControl from './SegmentedControl';
import SheetFrame from './SheetFrame';

type Tab = 'samples' | 'library';

const TABS = [
  { value: 'samples', label: 'Samples' },
  { value: 'library', label: 'Library' },
] as const;

const COLUMNS = 4;
const GUTTER = 2;

export interface PhotoSourceSheetProps {
  visible: boolean;
  onPickSample: (sample: CocoSample, uri: string) => void;
  onPickLibrary: () => void;
  // Why the last library attempt failed, or null.
  libraryNotice: string | null;
  onClose: () => void;
}

// Samples come first: they are the only scans the summary can score. Library is any photo.
export default function PhotoSourceSheet({
  visible,
  onPickSample,
  onPickLibrary,
  libraryNotice,
  onClose,
}: PhotoSourceSheetProps): ReactElement {
  const theme = useTheme();
  const styles = useMemo(() => createStyles(theme), [theme]);
  const [tab, setTab] = useState<Tab>('samples');
  const uris = useSampleUris(visible);
  const { width } = useWindowDimensions();
  const cell = Math.floor((width - 2 * metrics.sideMargin - GUTTER * (COLUMNS - 1)) / COLUMNS);

  return (
    <SheetFrame
      visible={visible}
      title="Choose a photo"
      closeLabel="Cancel"
      closeIsPlain
      onClose={onClose}
    >
      <GroupedSection bare tight>
        <SegmentedControl options={TABS} selected={tab} onChange={setTab} />
      </GroupedSection>

      {tab === 'samples' ? (
        <GroupedSection
          bare
          footer={`${COCO_SAMPLES.length} COCO photos with known answers, so the app can score both models on them. Picked by the phone's confidence alone, half above the bar and half below, never by which model got them right.`}
        >
          <View style={styles.grid}>
            {COCO_SAMPLES.map((sample) => {
              const uri = uris[sample.file];
              return (
                <Pressable
                  key={sample.file}
                  accessibilityRole="button"
                  accessibilityLabel={`Sample ${sample.file}`}
                  disabled={uri === undefined}
                  onPress={() => uri !== undefined && onPickSample(sample, uri)}
                  style={({ pressed }) => [
                    styles.cell,
                    { width: cell, height: cell },
                    pressed && styles.pressed,
                  ]}
                >
                  {uri !== undefined ? (
                    <Image source={{ uri }} style={styles.image} resizeMode="cover" />
                  ) : null}
                </Pressable>
              );
            })}
          </View>
        </GroupedSection>
      ) : (
        <GroupedSection
          bare
          footer="Any photo from your library. It has no known answer, so the session summary cannot score it."
        >
          <Pressable
            accessibilityRole="button"
            onPress={onPickLibrary}
            style={({ pressed }) => [styles.button, pressed && styles.pressed]}
          >
            <Text style={styles.buttonLabel}>Choose from Library</Text>
          </Pressable>
          {libraryNotice !== null ? <Text style={styles.notice}>{libraryNotice}</Text> : null}
        </GroupedSection>
      )}
    </SheetFrame>
  );
}

const createStyles = (theme: Palette) =>
  StyleSheet.create({
    grid: {
      flexDirection: 'row',
      flexWrap: 'wrap',
      gap: GUTTER,
      marginHorizontal: metrics.sideMargin,
      borderRadius: metrics.cardRadius,
      overflow: 'hidden',
    },
    cell: { backgroundColor: theme.fillTertiary },
    image: { width: '100%', height: '100%' },
    pressed: { opacity: 0.6 },
    button: {
      marginHorizontal: metrics.sideMargin,
      minHeight: metrics.buttonHeight,
      borderRadius: metrics.buttonRadius,
      alignItems: 'center',
      justifyContent: 'center',
      backgroundColor: theme.fillTertiary,
    },
    buttonLabel: { ...type.headline, color: theme.blue },
    notice: {
      ...type.footnote,
      color: theme.red,
      marginTop: 10,
      marginHorizontal: metrics.sideMargin,
    },
  });
