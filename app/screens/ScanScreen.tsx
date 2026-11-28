import { useCallback, useEffect, useState } from 'react';
import type { ReactElement } from 'react';
import {
  ActivityIndicator,
  Image,
  Pressable,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  View,
} from 'react-native';
import DecisionCard from '../components/DecisionCard';
import type { DecisionLine } from '../components/DecisionCard';
import GroupedSection from '../components/GroupedSection';
import ListRow from '../components/ListRow';
import type { RowTag } from '../components/ListRow';
import NetworkEstimateCard from '../components/NetworkEstimateCard';
import ResultSection from '../components/ResultSection';
import type { Correctness, ResultOutcome } from '../components/ResultSection';
import SegmentedControl from '../components/SegmentedControl';
import SourcePicker from '../components/SourcePicker';
import type { PickerTab } from '../components/SourcePicker';
import VerdictCard from '../components/VerdictCard';
import { useNetworkMonitor } from '../hooks/useNetworkMonitor';
import { useScan } from '../hooks/useScan';
import type { PathName, PathState, ScanState } from '../hooks/useScan';
import { useServerHealth } from '../hooks/useServerHealth';
import { pickFromCamera, pickFromLibrary } from '../services/pickPhoto';
import type { ChosenPhoto, PhotoOutcome, PhotoSource } from '../services/pickPhoto';
import { BUNDLED_SAMPLES, loadSample } from '../services/samples';
import type { BundledSample } from '../services/samples';
import { readRouterConfig, writeRouterConfig } from '../services/routerConfig';
import { readServerUrl, writeServerUrl } from '../services/serverConfig';
import { BUDGET_PRESETS, type BudgetPreset } from '../services/routerConfig';
import { colors, metrics, type } from '../theme/tokens';

const SOURCE_LABEL: Record<PhotoSource, string> = {
  camera: 'Camera',
  library: 'Photo library',
  sample: 'Samples',
};

const PATH_HEADER: Record<PathName, string> = {
  local: 'On device · MobileNetV3-Large',
  offload: 'Server · ConvNeXt-Base',
};

const BUDGET_OPTIONS = BUDGET_PRESETS.map((preset) => ({ value: preset.label, label: preset.label }));
const DEFAULT_BUDGET_PRESET: BudgetPreset = BUDGET_PRESETS[1];

function formatMs(ms: number): string {
  return `${Math.round(ms).toLocaleString('en-US')} ms`;
}

function formatBudget(budgetMs: number | null): string {
  return budgetMs === null ? 'None' : formatMs(budgetMs);
}

function formatSeconds(ageMs: number | null): string {
  return ageMs === null ? 'No estimate' : `${Math.round(ageMs / 1000)} s`;
}

function describeBasis(offloadSamples: number, probeSamples: number): string {
  if (offloadSamples + probeSamples === 0) return 'No measurements yet';
  const round = `${offloadSamples} round trip${offloadSamples === 1 ? '' : 's'}`;
  const probe = `${probeSamples} probe${probeSamples === 1 ? '' : 's'}`;
  return `${round} + ${probe}`;
}

// Cancelled and picked produce no message: cancelling is not an error, and a pick clears any old one.
function noticeFor(outcome: PhotoOutcome): string | null {
  switch (outcome.kind) {
    case 'cancelled':
    case 'picked':
      return null;
    case 'denied': {
      const hint = outcome.canAskAgain ? 'Try again to grant it.' : 'Enable it in Settings.';
      return `${SOURCE_LABEL[outcome.source]} access was denied. ${hint} The other sources still work.`;
    }
    case 'error':
      return `Could not load the photo: ${outcome.message}`;
  }
}

function correctnessOf(state: PathState, photo: ChosenPhoto | null): Correctness {
  if (state.status !== 'done' || photo?.trueSpecies == null) return 'unknown';
  return state.result.classIndex === photo.trueSpecies.label ? 'correct' : 'wrong';
}

function toOutcome(
  path: PathName,
  state: PathState,
  photo: ChosenPhoto | null,
  failureNote: string,
  latencyCaption?: string,
): ResultOutcome | null {
  switch (state.status) {
    case 'idle':
      return null;
    case 'running':
      return { status: 'running', text: path === 'offload' ? 'Waiting for the server…' : 'Running on device…' };
    case 'failed':
      return {
        status: 'failed',
        title: path === 'offload' ? 'Offload failed' : 'On-device run failed',
        reason: `${state.reason}${failureNote}`,
      };
    case 'done': {
      const r = state.result;
      const lines =
        path === 'offload'
          ? [
              { label: 'Server compute', value: formatMs(r.modelMs) },
              { label: 'Transfer and overhead', value: formatMs(r.latencyMs - r.modelMs) },
            ]
          : [
              { label: 'Decode and tensor', value: formatMs(r.latencyMs - r.modelMs) },
              { label: 'Model', value: formatMs(r.modelMs) },
            ];
      return {
        status: 'done',
        species: r.species,
        detail: `p = ${r.maxProbability.toFixed(2)} · top-2 margin ${r.top2Margin.toFixed(2)}`,
        correctness: correctnessOf(state, photo),
        latencyMs: r.latencyMs,
        latencyCaption,
        lines,
      };
    }
  }
}

function decisionIntent(scan: ScanState): string {
  const route = scan.decision?.route;
  if (route === undefined) return '';
  const predicted = route.predictedOffloadMs === null ? '' : formatMs(route.predictedOffloadMs);
  switch (route.reason) {
    case 'no_estimate':
      return 'No estimate was available, so an offload could not be shown to fit. The scan runs on the device.';
    case 'no_budget':
      return 'No budget is set, so every offload fits and the scan goes to the server.';
    case 'fits':
      return `Predicted ${predicted} fits the ${formatBudget(route.budgetMs)} budget, so the scan goes to the server.`;
    case 'exceeds':
      return `Predicted ${predicted} exceeds the ${formatBudget(route.budgetMs)} budget, so the scan stays on the phone.`;
  }
}

function decisionOutcome(scan: ScanState, fellBack: boolean): string {
  const route = scan.decision?.route;
  if (route === undefined) return '';
  if (fellBack) {
    if (scan.fallback.status === 'done' && scan.totalWaitedMs !== null) {
      const failedMs = scan.totalWaitedMs - scan.fallback.result.latencyMs;
      return `The decision was to offload and the offload failed: ${formatMs(failedMs)} of failed attempt plus a ${formatMs(scan.fallback.result.latencyMs)} local run.`;
    }
    return 'The decision was to offload, the offload failed, and the on-device run failed too.';
  }
  if (route.path === 'local' && scan.budgetMet === false) {
    return `${decisionIntent(scan)} The on-device run missed the budget too; it still answered.`;
  }
  const error = predictionError(scan, route.predictedOffloadMs, route.budgetMs);
  return error === null ? decisionIntent(scan) : `${error} ${decisionIntent(scan)}`;
}

// Prediction error and budget margin, as the signed-off mock words them; null when not computable.
function predictionError(scan: ScanState, predictedMs: number | null, budgetMs: number | null): string | null {
  if (scan.totalWaitedMs === null || predictedMs === null) return null;
  const delta = scan.totalWaitedMs - predictedMs;
  const vsPrediction = `${formatMs(Math.abs(delta))} ${delta > 0 ? 'over' : 'under'} the prediction`;
  if (budgetMs === null) return `${vsPrediction}.`;
  const margin = budgetMs - scan.totalWaitedMs;
  return `${vsPrediction}, ${formatMs(Math.abs(margin))} ${margin >= 0 ? 'under' : 'over'} the budget.`;
}

function decisionTag(scan: ScanState, settled: boolean): RowTag {
  if (!settled) return { label: 'before inference', tone: 'tint' };
  if (scan.decision?.route.budgetMs === null) return { label: 'no budget', tone: 'neutral' };
  return scan.budgetMet === true
    ? { label: 'within budget', tone: 'good' }
    : { label: 'over budget', tone: 'bad' };
}

function shortId(id: string): string {
  return id.length <= 8 ? id : `${id.slice(0, 4)}…${id.slice(-3)}`;
}

function photoCaption(photo: ChosenPhoto, sampleFile: string | null): string {
  const species = photo.trueSpecies === null ? 'unknown' : photo.trueSpecies.name;
  const source = sampleFile === null ? SOURCE_LABEL[photo.source] : `Sample ${sampleFile}`;
  return `${source} · true species ${species}`;
}

export default function ScanScreen(): ReactElement {
  const monitor = useNetworkMonitor();
  const scan = useScan({ getEstimate: monitor.getEstimate, recordOffload: monitor.recordOffload });
  const health = useServerHealth(monitor.recordProbe);
  const { reset, startScan } = scan;
  const { recheck } = health;
  const [tab, setTab] = useState<PickerTab>('sample');
  const [budgetPreset, setBudgetPreset] = useState<BudgetPreset>(DEFAULT_BUDGET_PRESET);
  const [recordOther, setRecordOther] = useState(false);
  const [chosen, setChosen] = useState<ChosenPhoto | null>(null);
  const [selectedSampleFile, setSelectedSampleFile] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [addressDraft, setAddressDraft] = useState('');
  const [addressMessage, setAddressMessage] = useState<string | null>(null);
  const [usingDefault, setUsingDefault] = useState(false);
  const [intervalDraft, setIntervalDraft] = useState('');
  const [allowanceDraft, setAllowanceDraft] = useState('');
  const [routerMessage, setRouterMessage] = useState<string | null>(null);
  // Re-renders each second so the estimate's age counts up while the user looks at it.
  const [, setTick] = useState(0);

  useEffect(() => {
    const timer = setInterval(() => setTick((t) => t + 1), 1000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    let active = true;
    readRouterConfig()
      .then(({ config }) => {
        if (!active) return;
        setIntervalDraft(String(config.probeIntervalMs));
        setAllowanceDraft(String(config.probeAllowanceMs));
      })
      .catch((error: unknown) => {
        if (active) setRouterMessage(`Could not read the saved router settings: ${String(error)}`);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    readServerUrl()
      .then((result) => {
        if (!active) return;
        setAddressDraft(result.url);
        setUsingDefault(result.usedDefault);
      })
      .catch((error: unknown) => {
        if (active) setAddressMessage(`Could not read the saved address: ${String(error)}`);
      });
    return () => {
      active = false;
    };
  }, []);

  // A failed offload can mean the server just went away; refresh the tag beside it.
  const offloadFailed =
    scan.phase === 'settled' && scan.decision?.route.path === 'offload' && scan.chosen.status === 'failed';
  useEffect(() => {
    if (offloadFailed) void recheck();
  }, [offloadFailed, recheck]);

  const handleOutcome = useCallback(
    (outcome: PhotoOutcome, sampleFile: string | null): void => {
      setNotice(noticeFor(outcome));
      // Cancelled keeps whatever was chosen before; only a real pick replaces it.
      if (outcome.kind === 'picked') {
        setChosen(outcome.photo);
        setSelectedSampleFile(sampleFile);
        reset();
      }
    },
    [reset],
  );

  const handleSample = useCallback(
    (sample: BundledSample): void => {
      void loadSample(sample).then((outcome) => handleOutcome(outcome, sample.file));
    },
    [handleOutcome],
  );
  const handleCamera = useCallback((): void => {
    void pickFromCamera().then((outcome) => handleOutcome(outcome, null));
  }, [handleOutcome]);
  const handleLibrary = useCallback((): void => {
    void pickFromLibrary().then((outcome) => handleOutcome(outcome, null));
  }, [handleOutcome]);

  const handleSaveAddress = useCallback(async (): Promise<void> => {
    try {
      await writeServerUrl(addressDraft);
      setAddressMessage('Saved.');
      setUsingDefault(false);
      await recheck();
    } catch (error) {
      setAddressMessage(error instanceof Error ? error.message : String(error));
    }
  }, [addressDraft, recheck]);

  const handleSaveRouter = useCallback(async (): Promise<void> => {
    try {
      await writeRouterConfig({
        probeIntervalMs: Number(intervalDraft),
        probeAllowanceMs: Number(allowanceDraft),
      });
      setRouterMessage('Saved. Takes effect the next time the app launches.');
    } catch (error) {
      setRouterMessage(error instanceof Error ? error.message : String(error));
    }
  }, [intervalDraft, allowanceDraft]);

  const { budgetMs } = budgetPreset;
  const handleBudgetChange = useCallback((label: string): void => {
    const preset = BUDGET_PRESETS.find((p) => p.label === label);
    if (preset !== undefined) setBudgetPreset(preset);
  }, []);
  const handleScan = useCallback((): void => {
    if (chosen !== null) void startScan(chosen, { budgetMs, recordOtherPath: recordOther, photoFile: selectedSampleFile });
  }, [chosen, startScan, budgetMs, recordOther, selectedSampleFile]);

  const busy = scan.phase === 'preparing' || scan.phase === 'running' || scan.phase === 'answered';
  const finished = scan.phase === 'settled' || scan.phase === 'prepare-failed';
  const answered = scan.phase === 'answered' || scan.phase === 'settled';
  const route = scan.decision?.route ?? null;
  const fellBack = scan.fallback.status !== 'idle';
  const otherPath: PathName | null = route === null ? null : route.path === 'offload' ? 'local' : 'offload';
  const estimate = monitor.getEstimate();

  let buttonLabel = 'Scan';
  if (scan.phase === 'preparing') buttonLabel = 'Preparing…';
  else if (scan.phase === 'running') buttonLabel = 'Scanning…';
  else if (scan.phase === 'answered') buttonLabel = 'Recording…';
  else if (finished) buttonLabel = 'Scan again';
  const buttonOff = chosen === null || busy;

  const decisionLines: DecisionLine[] = [];
  if (scan.decision !== null && route !== null) {
    decisionLines.push({
      label: 'Predicted round trip',
      value: route.predictedOffloadMs === null ? 'No estimate' : formatMs(route.predictedOffloadMs),
      tone: answered && route.reason === 'exceeds' ? 'bad' : 'strong',
    });
    decisionLines.push({ label: 'Budget', value: formatBudget(route.budgetMs) });
    decisionLines.push({ label: 'Estimate age at decision', value: formatSeconds(scan.decision.ageMs) });
    if (answered && scan.totalWaitedMs !== null) {
      decisionLines.push({
        label: fellBack ? 'You waited' : 'Actual',
        value: formatMs(scan.totalWaitedMs),
        tone: scan.budgetMet === false ? 'bad' : 'strong',
      });
    }
  }

  const answerPath: PathName | null = route === null ? null : fellBack ? 'local' : route.path;
  const chosenOutcome =
    route === null
      ? null
      : toOutcome(
          route.path,
          scan.chosen,
          chosen,
          fellBack ? ' The scan continued on device.' : '',
        );
  const fallbackOutcome = toOutcome('local', scan.fallback, chosen, '', 'local run alone');
  const otherOutcome = otherPath === null ? null : toOutcome(otherPath, scan.other, chosen, '');
  const chosenFooter =
    scan.phase === 'running' && route !== null
      ? route.path === 'offload'
        ? 'The on-device model is not running. One path per scan.'
        : 'The server is not being contacted. One path per scan.'
      : undefined;

  const answerRequestId =
    !fellBack && route?.path === 'offload' && scan.chosen.status === 'done' ? scan.chosen.result.requestId : null;

  return (
    <ScrollView style={styles.root} contentContainerStyle={styles.content}>
      <Text style={styles.largeTitle}>Scan</Text>

      <GroupedSection header="Latency budget" tight bare>
        <SegmentedControl options={BUDGET_OPTIONS} selected={budgetPreset.label} onChange={handleBudgetChange} disabled={busy} />
      </GroupedSection>

      <NetworkEstimateCard
        predictedMs={estimate.predictedOffloadMs}
        ageMs={estimate.ageMs}
        basis={describeBasis(estimate.offloadSamples, estimate.probeSamples)}
        stale={estimate.stale}
      />

      <SourcePicker
        activeTab={tab}
        samples={BUNDLED_SAMPLES}
        selectedSampleFile={selectedSampleFile}
        disabled={busy}
        onTabChange={setTab}
        onSelectSample={handleSample}
        onPickCamera={handleCamera}
        onPickLibrary={handleLibrary}
      />

      {chosen === null ? (
        <GroupedSection bare>
          <View style={[styles.photo, styles.photoEmpty]}>
            <Text style={styles.photoEmptyText}>Pick a sample bird photo,{'\n'}or take one with the camera</Text>
          </View>
        </GroupedSection>
      ) : (
        <GroupedSection tight footer={photoCaption(chosen, selectedSampleFile)} bare>
          <View style={[styles.photo, styles.photoStrip]}>
            <Image source={{ uri: chosen.uri }} style={styles.photoImage} resizeMode="cover" />
            {scan.prepared !== null ? (
              <View style={styles.pills}>
                <Text style={styles.pill}>
                  {scan.prepared.width} × {scan.prepared.height}
                </Text>
                <Text style={styles.pill}>{`${scan.prepared.byteCount.toLocaleString('en-US')} B`}</Text>
              </View>
            ) : null}
          </View>
        </GroupedSection>
      )}

      <Pressable
        accessibilityRole="button"
        disabled={buttonOff}
        onPress={handleScan}
        style={[styles.button, finished && styles.buttonSecondary, buttonOff && styles.buttonDisabled]}
      >
        <Text style={[styles.buttonLabel, finished && styles.buttonLabelSecondary]}>{buttonLabel}</Text>
      </Pressable>

      <GroupedSection footer="Runs the rejected path after your answer, for the log only. Never counted in the scan's cost.">
        <ListRow
          isFirst
          label="Record the other path"
          trailing={<Switch value={recordOther} onValueChange={setRecordOther} disabled={busy} />}
        />
      </GroupedSection>

      {scan.modelError !== null ? (
        <GroupedSection>
          <ListRow isFirst title="On-device model unavailable" titleTone="bad" subtitle={scan.modelError} />
        </GroupedSection>
      ) : null}

      {notice !== null ? (
        <GroupedSection>
          <ListRow isFirst title="Photo not loaded" titleTone="bad" subtitle={notice} />
        </GroupedSection>
      ) : null}

      {scan.phase === 'prepare-failed' ? (
        <GroupedSection>
          <ListRow
            isFirst
            title="Could not prepare the photo"
            titleTone="bad"
            subtitle={scan.prepareError ?? 'Unknown error'}
          />
        </GroupedSection>
      ) : null}

      {route !== null ? (
        <DecisionCard
          title={fellBack ? 'Offload → on device' : route.path === 'offload' ? 'Offload' : 'On device'}
          tag={decisionTag(scan, answered)}
          lines={decisionLines}
          footer={answered ? decisionOutcome(scan, fellBack) : decisionIntent(scan)}
        />
      ) : null}

      {route !== null && chosenOutcome !== null ? (
        <ResultSection
          header={
            fellBack
              ? 'Offload'
              : scan.other.status === 'idle'
                ? PATH_HEADER[route.path]
                : `${PATH_HEADER[route.path]} · chosen`
          }
          variant="chosen"
          outcome={chosenOutcome}
          footer={chosenFooter}
        />
      ) : null}

      {fallbackOutcome !== null ? (
        <ResultSection header="On device · fallback" variant="chosen" outcome={fallbackOutcome} />
      ) : null}

      {otherPath !== null && otherOutcome !== null ? (
        <ResultSection
          header={`${PATH_HEADER[otherPath]} · not chosen`}
          variant="not-chosen"
          outcome={otherOutcome}
          footer="Ran after your answer. Excluded from the scan's cost."
        />
      ) : null}

      {scan.verdict !== null ? (
        <VerdictCard
          latency={scan.verdict.latency}
          accuracy={scan.verdict.accuracy}
          note={scan.verdict.bothFitBudget ? { label: 'Both fit the budget', value: 'accuracy decides' } : undefined}
          footer="The live “who actually won” label, measured on this scan."
        />
      ) : null}

      {scan.record.status !== 'idle' && answerPath !== null ? (
        <GroupedSection
          header="Record"
          footer={
            scan.record.status === 'dropped'
              ? 'The record could not be sent and was dropped. Nothing will retry it.'
              : 'Sent after your answer was on screen, so recording never lengthens a scan.'
          }
        >
          {scan.record.status === 'sending' ? (
            <ListRow isFirst label="Sending the record…" trailing={<ActivityIndicator />} />
          ) : scan.record.status === 'sent' ? (
            <>
              <ListRow isFirst label="Decision, inputs and outcome" tag={{ label: 'sent', tone: 'good' }} />
              {answerRequestId !== null ? (
                <ListRow label="Linked server row" value={shortId(answerRequestId)} />
              ) : null}
            </>
          ) : (
            <ListRow isFirst label={scan.record.reason} tag={{ label: 'not sent', tone: 'warn' }} />
          )}
        </GroupedSection>
      ) : null}

      <GroupedSection
        header="Server"
        footer="Probe settings are read once at launch, so a saved change applies after the app restarts."
      >
        <ListRow
          isFirst
          label="Status"
          tag={{
            label: health.status,
            tone: health.status === 'reachable' ? 'good' : health.status === 'unreachable' ? 'bad' : 'neutral',
          }}
        />
        {health.latencyMs !== null ? <ListRow label="Health round trip" value={formatMs(health.latencyMs)} /> : null}
        {health.reason !== null ? <ListRow label="Reason" value={health.reason} /> : null}
        <TextInput
          value={addressDraft}
          onChangeText={setAddressDraft}
          autoCapitalize="none"
          autoCorrect={false}
          keyboardType="url"
          editable={!busy}
          style={styles.addressInput}
        />
        <ListRow label="Save and check" onPress={handleSaveAddress} disabled={busy} />
        {usingDefault ? <ListRow label="No saved address; using the default." /> : null}
        {addressMessage !== null ? <ListRow label={addressMessage} /> : null}
        <ListRow label="Probe interval (ms)" />
        <TextInput
          value={intervalDraft}
          onChangeText={setIntervalDraft}
          keyboardType="numeric"
          editable={!busy}
          style={styles.addressInput}
        />
        <ListRow label="Probe allowance (ms)" />
        <TextInput
          value={allowanceDraft}
          onChangeText={setAllowanceDraft}
          keyboardType="numeric"
          editable={!busy}
          style={styles.addressInput}
        />
        <ListRow label="Save probe settings" onPress={handleSaveRouter} disabled={busy} />
        {routerMessage !== null ? <ListRow label={routerMessage} /> : null}
      </GroupedSection>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.groupedBackground },
  content: { paddingTop: 60, paddingBottom: 32 },
  largeTitle: {
    ...type.largeTitle,
    color: colors.label,
    marginLeft: metrics.sideMargin,
    marginBottom: 14,
  },
  photo: {
    marginHorizontal: metrics.sideMargin,
    borderRadius: metrics.cardRadius,
    overflow: 'hidden',
    justifyContent: 'flex-end',
  },
  photoEmpty: {
    aspectRatio: 1,
    alignItems: 'center',
    justifyContent: 'center',
    padding: 24,
    backgroundColor: colors.fillQuaternary,
    borderWidth: metrics.hairline,
    borderStyle: 'dashed',
    borderColor: colors.labelTertiary,
  },
  photoEmptyText: { ...type.subheadline, color: colors.labelSecondary, textAlign: 'center' },
  photoStrip: { aspectRatio: 2.6, backgroundColor: colors.fillQuaternary },
  photoImage: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 },
  pills: { flexDirection: 'row', justifyContent: 'space-between', padding: 10 },
  pill: {
    ...type.caption2,
    color: colors.white,
    backgroundColor: colors.scrim,
    paddingHorizontal: 9,
    paddingVertical: 4,
    borderRadius: metrics.tagRadius,
    overflow: 'hidden',
  },
  button: {
    minHeight: metrics.buttonHeight,
    marginHorizontal: metrics.sideMargin,
    marginBottom: metrics.sectionGap,
    borderRadius: metrics.buttonRadius,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.blue,
  },
  buttonSecondary: { backgroundColor: colors.fillTertiary },
  buttonDisabled: { opacity: 0.35 },
  buttonLabel: { ...type.headline, color: colors.white },
  buttonLabelSecondary: { color: colors.blue },
  addressInput: {
    ...type.body,
    minHeight: metrics.minRowHeight,
    paddingHorizontal: metrics.sideMargin,
    color: colors.label,
  },
});
