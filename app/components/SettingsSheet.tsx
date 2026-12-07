import { useEffect, useMemo, useState } from 'react';
import type { ReactElement } from 'react';
import { StyleSheet, Switch, Text, TextInput, View } from 'react-native';
import { REFERENCE_UPLOAD_BYTES, type ModelStatus } from '../hooks/useNetworkMonitor';
import type { UseServerHealth } from '../hooks/useServerHealth';
import type { UseServerSettings } from '../hooks/useServerSettings';
import type { Budget } from '../services/budgetSetting';
import { formatMs } from '../services/explain';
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

const CALIBRATION_LENGTHS = ['100', '300', '500'].map((value) => ({ value, label: value }));
const DEFAULT_CALIBRATION_LENGTH = '300';
// A run averages about 12 s an image: ~10 s of random wait plus the scan itself.
const SECONDS_PER_IMAGE = 12;

export interface SettingsSheetProps {
  visible: boolean;
  budgetMs: Budget;
  onBudgetChange: (budgetMs: Budget) => void;
  budgetSaveError: string | null;
  // Read at render, and again each second while open, so the estimate's age counts up.
  getEstimate: (payloadBytes: number | null) => NetworkEstimate;
  modelStatus: ModelStatus;
  health: UseServerHealth;
  server: UseServerSettings;
  recordOtherPath: boolean;
  onRecordOtherPathChange: (value: boolean) => void;
  // Starts a calibration run of this many images; the screen closes the sheet.
  onStartCalibration: (length: number) => void;
  onClose: () => void;
}

function describeEstimator(estimate: NetworkEstimate, modelStatus: ModelStatus): string {
  if (estimate.estimator === 'model' && modelStatus.status === 'fitted') {
    return `Fitted model · ${modelStatus.fitScans} scans`;
  }
  const allowance = `Fallback · ping + ${Math.round(estimate.probeAllowanceMs)} ms`;
  if (estimate.offloadSamples + estimate.probeSamples === 0) return allowance;
  return `${allowance} · ${describeBasis(estimate.offloadSamples, estimate.probeSamples)}`;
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
  modelStatus,
  health,
  server,
  recordOtherPath,
  onRecordOtherPathChange,
  onStartCalibration,
  onClose,
}: SettingsSheetProps): ReactElement {
  const theme = useTheme();
  const styles = useMemo(() => createStyles(theme), [theme]);
  const [, setTick] = useState(0);
  const [calibrationLength, setCalibrationLength] = useState(DEFAULT_CALIBRATION_LENGTH);

  useEffect(() => {
    if (!visible) return;
    const timer = setInterval(() => setTick((t) => t + 1), 1000);
    return () => clearInterval(timer);
  }, [visible]);

  const estimate = getEstimate(REFERENCE_UPLOAD_BYTES);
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

      <GroupedSection
        header="Network"
        footer={
          modelStatus.status === 'fallback'
            ? `The estimate is for a 200 KB photo. Fallback in use: ${modelStatus.reason}.`
            : 'The estimate is for a 200 KB photo.'
        }
      >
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
        <ListRow label="Based on" value={describeEstimator(estimate, modelStatus)} />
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

      <GroupedSection
        header="Calibration"
        tight
        bare
        footer={`Scans COCO test images from the server, both paths every time, with random waits. About ${Math.round((Number(calibrationLength) * SECONDS_PER_IMAGE) / 60)} min for ${calibrationLength}. Recorded as calibration, never as evaluation.`}
      >
        <SegmentedControl
          options={CALIBRATION_LENGTHS}
          selected={calibrationLength}
          onChange={setCalibrationLength}
        />
        <View style={styles.startGap} />
        <View style={styles.startCard}>
          <ListRow
            isFirst
            leading={<Text style={styles.action}>Start calibration run</Text>}
            onPress={() => onStartCalibration(Number(calibrationLength))}
          />
        </View>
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
    action: { ...type.body, color: theme.blue },
    startGap: { height: 8 },
    startCard: {
      backgroundColor: theme.groupedSecondary,
      borderRadius: metrics.cardRadius,
      marginHorizontal: metrics.sideMargin,
      overflow: 'hidden',
    },
    fieldWide: { flex: 1, minWidth: metrics.minRowHeight * 4 },
  });
