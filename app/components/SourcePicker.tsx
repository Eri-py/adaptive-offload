import type { ReactElement } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import type { BundledSample } from '../services/samples';
import { colors, metrics, type } from '../theme/tokens';
import GroupedSection from './GroupedSection';
import ListRow from './ListRow';
import SegmentedControl from './SegmentedControl';
import type { SegmentOption } from './SegmentedControl';

export type PickerTab = 'sample' | 'camera' | 'library';

const TABS: readonly SegmentOption<PickerTab>[] = [
  { value: 'sample', label: 'Samples' },
  { value: 'camera', label: 'Camera' },
  { value: 'library', label: 'Library' },
];

export interface SourcePickerProps {
  activeTab: PickerTab;
  samples: readonly BundledSample[];
  selectedSampleFile: string | null;
  disabled: boolean;
  onTabChange: (tab: PickerTab) => void;
  onSelectSample: (sample: BundledSample) => void;
  onPickCamera: () => void;
  onPickLibrary: () => void;
}

export default function SourcePicker({
  activeTab,
  samples,
  selectedSampleFile,
  disabled,
  onTabChange,
  onSelectSample,
  onPickCamera,
  onPickLibrary,
}: SourcePickerProps): ReactElement {
  return (
    <View>
      <GroupedSection tight bare>
        <SegmentedControl options={TABS} selected={activeTab} onChange={onTabChange} disabled={disabled} />
      </GroupedSection>

      {activeTab === 'sample' ? (
        <GroupedSection>
          {samples.map((sample, index) => (
            <ListRow
              key={sample.file}
              isFirst={index === 0}
              label={sample.trueSpecies.name}
              value={sample.file}
              trailing={
                selectedSampleFile === sample.file ? <Text style={styles.check}>{'✓'}</Text> : undefined
              }
              onPress={() => onSelectSample(sample)}
              disabled={disabled}
            />
          ))}
        </GroupedSection>
      ) : (
        <Pressable
          accessibilityRole="button"
          disabled={disabled}
          onPress={activeTab === 'camera' ? onPickCamera : onPickLibrary}
          style={({ pressed }) => [styles.button, (pressed || disabled) && styles.buttonDim]}
        >
          <Text style={styles.buttonLabel}>{activeTab === 'camera' ? 'Take a photo' : 'Choose from library'}</Text>
        </Pressable>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  check: { ...type.headline, color: colors.blue },
  button: {
    minHeight: metrics.buttonHeight,
    marginHorizontal: metrics.sideMargin,
    marginBottom: metrics.sectionGap,
    borderRadius: metrics.buttonRadius,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.fillTertiary,
  },
  buttonDim: { opacity: 0.4 },
  buttonLabel: { ...type.headline, color: colors.blue },
});
