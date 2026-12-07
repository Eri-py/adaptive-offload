import { useMemo } from 'react';
import type { ReactElement } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import type { ScanOutcome } from '../services/detectionScanRecord';
import { explain } from '../services/explain';
import type { Tone } from '../services/explain';
import { metrics, tabularNums, type } from '../theme/tokens';
import type { Palette } from '../theme/tokens';
import { useTheme } from '../theme/useTheme';
import GroupedSection from './GroupedSection';
import ListRow from './ListRow';
import SheetFrame from './SheetFrame';
import StageGlyph from './StageGlyph';

export interface ExplainerSheetProps {
  visible: boolean;
  // The scan to explain; null while it is still finishing.
  outcome: ScanOutcome | null;
  // Median server compute measured this session, for the "Server GPU time" figure.
  serverComputeMedianMs: number | null;
  onClose: () => void;
}

// One scan's story: the decision in a sentence, then the evidence, with every figure labelled by
// where it came from. Savings and costs get equal weight.
export default function ExplainerSheet({
  visible,
  outcome,
  serverComputeMedianMs,
  onClose,
}: ExplainerSheetProps): ReactElement {
  const theme = useTheme();
  const styles = useMemo(() => createStyles(theme), [theme]);
  const explanation = useMemo(
    () => (outcome === null ? null : explain(outcome, serverComputeMedianMs)),
    [outcome, serverComputeMedianMs],
  );
  const kickerColor: Record<Tone, string> = {
    phone: theme.labelSecondary,
    server: theme.blue,
    kept: theme.orange,
  };

  return (
    <SheetFrame visible={visible} title="How it got this" onClose={onClose}>
      {explanation === null ? (
        <Text style={styles.pending}>Still finishing this scan…</Text>
      ) : (
        <>
          <View style={styles.verdict}>
            <Text style={[styles.kicker, { color: kickerColor[explanation.tone] }]}>
              {explanation.kicker.toUpperCase()}
            </Text>
            <Text style={styles.headline}>{explanation.headline}</Text>
            <Text style={styles.sentence}>
              {explanation.sentence.map((segment, index) => (
                <Text key={index} style={segment.strong ? styles.num : undefined}>
                  {segment.text}
                </Text>
              ))}
            </Text>
          </View>

          <GroupedSection header="What ran" footer={explanation.stagesFooter ?? undefined}>
            {explanation.stages.map((stage, index) => (
              <ListRow
                key={stage.stage}
                isFirst={index === 0}
                label={stage.label}
                value={stage.value}
                valueTone={stage.strong ? 'strong' : undefined}
                skipped={stage.skipped}
                leading={
                  stage.stage === 'total' ? undefined : (
                    <StageGlyph stage={stage.stage} skipped={stage.skipped} />
                  )
                }
              />
            ))}
          </GroupedSection>

          {explanation.sections.map((section) => (
            <GroupedSection
              key={section.title}
              header={section.title}
              footer={section.footer ?? undefined}
            >
              {section.rows.map((row, index) => (
                <ListRow
                  key={`${row.label}-${index}`}
                  isFirst={index === 0}
                  label={row.label}
                  source={row.source}
                  value={row.value}
                  valueTone={row.strong ? 'strong' : undefined}
                />
              ))}
            </GroupedSection>
          ))}
        </>
      )}
    </SheetFrame>
  );
}

const createStyles = (theme: Palette) =>
  StyleSheet.create({
    verdict: { paddingHorizontal: metrics.sideMargin, paddingTop: 4, paddingBottom: 22 },
    kicker: { ...type.footnote, fontWeight: '600' },
    headline: {
      ...type.title2,
      fontWeight: '700',
      lineHeight: 28,
      color: theme.label,
      marginTop: 2,
      marginBottom: 6,
    },
    sentence: { ...type.body, lineHeight: 22, color: theme.label },
    num: { ...tabularNums, fontWeight: '600' },
    pending: { ...type.body, color: theme.labelSecondary, textAlign: 'center', padding: 40 },
  });
