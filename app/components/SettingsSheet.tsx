import { useEffect, useMemo, useState } from 'react';
import type { ReactElement } from 'react';
import { StyleSheet, Switch, TextInput } from 'react-native';
import type { UseServerHealth } from '../hooks/useServerHealth';
import type { UseServerSettings } from '../hooks/useServerSettings';
import type { Budget } from '../services/budgetSetting';
import type { NetworkEstimate } from '../services/networkEstimate';
import { BUDGET_PRESETS } from '../services/routerConfig';
import { metrics, tabularNums, type } from '../theme/tokens';
import type { Palette } from '../theme/tokens';
import { useTheme } from '../theme/useTheme';
import GroupedSection from './GroupedSection';
import ListRow from './ListRow';
import SegmentedControl from './SegmentedControl';
import SheetFrame from './SheetFrame';

const BUDGET_OPTIONS = BUDGET_PRESETS.map((preset) => ({
  value: preset.label,
  label: preset.label,
}));

export interface SettingsSheetProps {
  visible: boolean;
  budgetMs: Budget;
  onBudgetChange: (budgetMs: Budget) => void;
  budgetSaveError: string | null;
  // Read at render, and again each second while open, so the estimate's age counts up.
  getEstimate: () => NetworkEstimate;
  health: UseServerHealth;
  server: UseServerSettings;
  recordOtherPath: boolean;
  onRecordOtherPathChange: (value: boolean) => void;
  onClose: () => void;
}

function formatMs(ms: number): string {
  return `${Math.round(ms).toLocaleString('en-US')} ms`;
}

function describeBasis(offloadSamples: number, probeSamples: number): string {
  if (offloadSamples + probeSamples === 0) return 'No measurements yet';
  const round = `${offloadSamples} round trip${offloadSamples === 1 ? '' : 's'}`;
  const probe = `${probeSamples} probe${probeSamples === 1 ? '' : 's'}`;
  return `${round} + ${probe}`;
}

// Everything the research screens kept in view, now one sheet deep.
export default function SettingsSheet({
  visible,
  budgetMs,
  onBudgetChange,
  budgetSaveError,
  getEstimate,
  health,
  server,
  recordOtherPath,
  onRecordOtherPathChange,
  onClose,
}: SettingsSheetProps): ReactElement {
  const theme = useTheme();
  const styles = useMemo(() => createStyles(theme), [theme]);
  const [, setTick] = useState(0);

  useEffect(() => {
    if (!visible) return;
    const timer = setInterval(() => setTick((t) => t + 1), 1000);
    return () => clearInterval(timer);
  }, [visible]);

  const estimate = getEstimate();
  const selectedPreset = BUDGET_PRESETS.find((p) => p.budgetMs === budgetMs) ?? BUDGET_PRESETS[1];
  const healthTone =
    health.status === 'reachable' ? 'good' : health.status === 'unreachable' ? 'bad' : 'neutral';

  return (
    <SheetFrame visible={visible} title="Settings" onClose={onClose}>
      <GroupedSection
        header="Latency budget"
        tight
        bare
        footer={
          budgetSaveError === null
            ? 'An unsure photo is sent to the server only if the round trip is expected to fit.'
            : `Could not save the budget: ${budgetSaveError}`
        }
      >
        <SegmentedControl
          options={BUDGET_OPTIONS}
          selected={selectedPreset.label}
          onChange={(label) => {
            const preset = BUDGET_PRESETS.find((p) => p.label === label);
            if (preset !== undefined) onBudgetChange(preset.budgetMs);
          }}
        />
      </GroupedSection>

      <GroupedSection header="Network">
        <ListRow
          isFirst
          label="Round trip estimate"
          value={
            estimate.predictedOffloadMs === null
              ? 'No estimate'
              : formatMs(estimate.predictedOffloadMs)
          }
          valueTone="strong"
        />
        <ListRow
          label="Updated"
          value={estimate.ageMs === null ? '—' : `${Math.round(estimate.ageMs / 1000)} s ago`}
        />
        <ListRow
          label="Based on"
          value={describeBasis(estimate.offloadSamples, estimate.probeSamples)}
        />
      </GroupedSection>

      <GroupedSection
        header="Server"
        footer={
          server.addressMessage ??
          (server.usingDefault ? 'No saved address; using the default.' : undefined)
        }
      >
        <ListRow
          isFirst
          label="Status"
          value={health.latencyMs === null ? undefined : formatMs(health.latencyMs)}
          tag={{ label: health.status, tone: healthTone }}
        />
        {health.reason !== null ? <ListRow label="Reason" value={health.reason} /> : null}
        <ListRow
          label="Address"
          trailing={
            <TextInput
              value={server.addressDraft}
              onChangeText={server.setAddressDraft}
              autoCapitalize="none"
              autoCorrect={false}
              keyboardType="url"
              placeholderTextColor={theme.labelTertiary}
              style={[styles.field, styles.fieldWide]}
            />
          }
        />
        <ListRow label="Save and check" onPress={() => void server.saveAddress()} />
      </GroupedSection>

      <GroupedSection
        header="Probes"
        footer={
          server.routerMessage ??
          'Probe settings are read once at launch, so a saved change applies after the app restarts.'
        }
      >
        <ListRow
          isFirst
          label="Interval (ms)"
          trailing={
            <TextInput
              value={server.intervalDraft}
              onChangeText={server.setIntervalDraft}
              keyboardType="numeric"
              style={styles.field}
            />
          }
        />
        <ListRow
          label="Allowance (ms)"
          trailing={
            <TextInput
              value={server.allowanceDraft}
              onChangeText={server.setAllowanceDraft}
              keyboardType="numeric"
              style={styles.field}
            />
          }
        />
        <ListRow label="Save probe settings" onPress={() => void server.saveRouter()} />
      </GroupedSection>

      <GroupedSection
        header="Evaluation"
        footer="After answering, time the path that wasn't chosen and record both. For the report; leave off for demos."
      >
        <ListRow
          isFirst
          label="Also run the other path"
          trailing={<Switch value={recordOtherPath} onValueChange={onRecordOtherPathChange} />}
        />
      </GroupedSection>
    </SheetFrame>
  );
}

const createStyles = (theme: Palette) =>
  StyleSheet.create({
    field: {
      ...type.subheadline,
      ...tabularNums,
      minWidth: 90,
      paddingHorizontal: 10,
      paddingVertical: 8,
      borderRadius: 8,
      textAlign: 'right',
      color: theme.label,
      backgroundColor: theme.groupedTertiary,
    },
    fieldWide: { flex: 1, minWidth: metrics.minRowHeight * 4 },
  });
