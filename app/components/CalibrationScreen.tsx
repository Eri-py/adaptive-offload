import { useMemo } from 'react';
import type { ReactElement } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import type { CalibrationRunView } from '../hooks/useCalibrationRun';
import { MAX_CONSECUTIVE_FAILURES } from '../services/calibrationRun';
import type { CalibrationState } from '../services/calibrationRun';
import { formatMs } from '../services/explain';
import { metrics, tabularNums, type } from '../theme/tokens';
import type { Palette } from '../theme/tokens';
import { useTheme } from '../theme/useTheme';
import GroupedSection from './GroupedSection';
import ListRow from './ListRow';

export interface CalibrationScreenProps {
  run: CalibrationRunView;
  onStop: () => void;
  onDone: () => void;
  // Injected so the remaining-time estimate is testable; defaults to the wall clock.
  now?: () => number;
}

const MS_PER_MINUTE = 60000;

function formatClock(ms: number): string {
  return new Date(ms).toLocaleTimeString('en-GB');
}

// Decimal, the unit the round-trip model fits in.
const BYTES_PER_KB = 1000;

function formatKb(bytes: number): string {
  return `${Math.round(bytes / BYTES_PER_KB).toLocaleString('en-US')} KB`;
}

// Remaining time from the pace so far (waits included), or null before the first image is done.
function describeRemaining(state: CalibrationState, nowMs: number): string | null {
  if (state.done === 0) return null;
  const perImageMs = (nowMs - state.startedAt) / state.done;
  const minutes = Math.max(
    1,
    Math.round((perImageMs * (state.length - state.done)) / MS_PER_MINUTE),
  );
  return `about ${minutes} min left`;
}

function describeStep(state: CalibrationState): { label: string; value?: string; footer: string } {
  switch (state.step) {
    case 'downloading':
      return {
        label: 'Downloading the next image',
        footer: 'Images come from the server one at a time.',
      };
    case 'waiting':
      return {
        label: 'Waiting before the next scan',
        value: `${Math.ceil(state.waitLeftMs / 1000)} s`,
        footer:
          'A random 0–20 s wait lets the network go idle, so the wake-up cost is measured too. The next image is already downloaded.',
      };
    case 'scanning':
      return {
        label: 'Scanning',
        footer: 'Both paths run for every image, so the round trip is always measured.',
      };
  }
}

function describeFound(state: CalibrationState): string {
  const server = state.serverFound === null ? '—' : String(state.serverFound);
  const known = state.known === null ? '' : ` of ${state.known}`;
  return `Phone ${state.phoneFound ?? '—'} · Server ${server}${known}`;
}

export default function CalibrationScreen({
  run,
  onStop,
  onDone,
  now = Date.now,
}: CalibrationScreenProps): ReactElement {
  const theme = useTheme();
  const styles = useMemo(() => createStyles(theme), [theme]);
  const insets = useSafeAreaInsets();
  const { state, end, lastFailure, warning } = run;
  const running = end === null;
  const fraction = state.length === 0 ? 0 : state.done / state.length;
  const accent = end === 'completed' ? theme.green : end === null ? theme.blue : theme.red;
  const step = describeStep(state);
  const remaining = running ? describeRemaining(state, now()) : null;
  const hasLastScan = state.measuredRoundTripMs !== null;

  const heroTitle = end === 'completed' ? 'Run complete' : end === null ? null : 'Stopped';

  return (
    <View style={styles.root}>
      <View style={[styles.navbar, { paddingTop: insets.top + 8 }]}>
        <Pressable
          accessibilityRole="button"
          onPress={running ? onStop : onDone}
          style={({ pressed }) => pressed && styles.pressed}
        >
          <Text style={[styles.navButton, { color: running ? theme.red : theme.blue }]}>
            {running ? 'Stop' : 'Done'}
          </Text>
        </Pressable>
      </View>
      <ScrollView contentContainerStyle={{ paddingBottom: insets.bottom + 24 }}>
        <Text style={styles.largeTitle}>Calibration</Text>
        <View style={styles.hero}>
          {heroTitle === null ? (
            <Text style={styles.heroCount}>
              {state.done} <Text style={styles.heroOf}>of {state.length}</Text>
            </Text>
          ) : (
            <Text style={[styles.heroCount, { color: accent }]}>{heroTitle}</Text>
          )}
          <Text style={styles.heroSub}>
            {running
              ? `COCO test images${remaining === null ? '' : ` · ${remaining}`}`
              : `${state.done} of ${state.length} images`}
          </Text>
        </View>
        <View style={styles.progress}>
          <View
            style={[
              styles.progressFill,
              { width: `${Math.round(fraction * 100)}%`, backgroundColor: accent },
            ]}
          />
        </View>

        {running ? (
          <>
            <GroupedSection footer={step.footer}>
              <ListRow
                isFirst
                label={step.label}
                value={step.value}
                valueTone="strong"
                leading={<ActivityIndicator color={theme.labelSecondary} />}
              />
            </GroupedSection>
            {hasLastScan ? (
              <GroupedSection
                header={state.imageId === null ? 'Last scan' : `Last scan · image ${state.imageId}`}
              >
                <ListRow
                  isFirst
                  label="Round trip, predicted"
                  value={
                    state.predictedRoundTripMs === null ? '—' : formatMs(state.predictedRoundTripMs)
                  }
                />
                <ListRow
                  label="Round trip, measured"
                  value={formatMs(state.measuredRoundTripMs ?? 0)}
                  valueTone="strong"
                />
                <ListRow
                  label="Ping · upload · idle"
                  value={[
                    state.pingMs === null ? '—' : formatMs(state.pingMs),
                    state.payloadBytes === null ? '—' : formatKb(state.payloadBytes),
                    state.idleMs === null ? '—' : `${Math.round(state.idleMs / 1000)} s`,
                  ].join(' · ')}
                />
                <ListRow label="Objects found" value={describeFound(state)} />
              </GroupedSection>
            ) : null}
          </>
        ) : end !== 'completed' ? (
          <GroupedSection>
            <ListRow
              isFirst
              title={end === 'stopped_user' ? 'Stopped by you' : 'Stopped after failures'}
              titleTone={end === 'stopped_user' ? 'default' : 'bad'}
              subtitle={
                end === 'stopped_user'
                  ? 'Every finished scan is recorded; start a new run when you are ready.'
                  : `${MAX_CONSECUTIVE_FAILURES} scans in a row failed${
                      lastFailure === null ? '' : ` (${lastFailure})`
                    }. Every finished scan is recorded; start a new run once the problem is fixed.`
              }
            />
          </GroupedSection>
        ) : null}

        {warning === null ? null : (
          <GroupedSection>
            <ListRow isFirst title="Warning" titleTone="bad" subtitle={warning} />
          </GroupedSection>
        )}

        <GroupedSection
          header="This run"
          footer={
            running
              ? 'Keep the app open and the phone plugged in; the screen stays on while the run is going.'
              : end === 'completed'
                ? 'Next: fit the round-trip model on the computer, then rebuild the app so it ships the fitted model.'
                : undefined
          }
        >
          <ListRow isFirst label="Recorded" value={String(state.recorded)} valueTone="strong" />
          <ListRow label="Failed" value={String(state.failed)} />
          {running ? null : (
            <>
              <ListRow label="Started" value={formatClock(state.startedAt)} />
              <ListRow
                label="Finished"
                value={state.endedAt === null ? '—' : formatClock(state.endedAt)}
              />
            </>
          )}
        </GroupedSection>
      </ScrollView>
    </View>
  );
}

const createStyles = (theme: Palette) =>
  StyleSheet.create({
    root: { flex: 1, backgroundColor: theme.groupedBackground },
    navbar: {
      flexDirection: 'row',
      justifyContent: 'flex-end',
      paddingHorizontal: metrics.sideMargin,
      paddingBottom: 4,
    },
    navButton: { ...type.body, fontWeight: '600' },
    pressed: { opacity: 0.4 },
    largeTitle: {
      ...type.largeTitle,
      color: theme.label,
      paddingHorizontal: metrics.sideMargin,
      paddingBottom: 8,
    },
    hero: { paddingHorizontal: metrics.sideMargin, paddingBottom: 14 },
    heroCount: { ...type.largeTitle, ...tabularNums, color: theme.label },
    heroOf: { fontWeight: '600', color: theme.labelSecondary },
    heroSub: { ...type.subheadline, color: theme.labelSecondary },
    progress: {
      height: 6,
      borderRadius: 999,
      marginHorizontal: metrics.sideMargin,
      marginBottom: 18,
      overflow: 'hidden',
      backgroundColor: theme.fillTertiary,
    },
    progressFill: { height: '100%', borderRadius: 999 },
  });
