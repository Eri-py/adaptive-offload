import { useCallback, useEffect, useMemo, useState } from 'react';
import type { ReactElement } from 'react';
import {
  ActivityIndicator,
  Linking,
  Pressable,
  StyleSheet,
  Text,
  useWindowDimensions,
  View,
} from 'react-native';
import { CameraView } from 'expo-camera';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import CalibrationScreen from '../components/CalibrationScreen';
import CameraPermissionNotice from '../components/CameraPermissionNotice';
import ExplainerSheet from '../components/ExplainerSheet';
import FrozenFrame from '../components/FrozenFrame';
import LibraryTile from '../components/LibraryTile';
import PhotoSourceSheet from '../components/PhotoSourceSheet';
import ResultPanel from '../components/ResultPanel';
import SessionCapsule from '../components/SessionCapsule';
import SessionSummarySheet from '../components/SessionSummarySheet';
import SettingsSheet from '../components/SettingsSheet';
import ShutterButton from '../components/ShutterButton';
import { useBudget } from '../hooks/useBudget';
import { useCalibrationRun } from '../hooks/useCalibrationRun';
import { useDetectionScan } from '../hooks/useDetectionScan';
import { useNetworkMonitor } from '../hooks/useNetworkMonitor';
import { usePhotoCapture } from '../hooks/usePhotoCapture';
import { useServerHealth } from '../hooks/useServerHealth';
import { useServerSettings } from '../hooks/useServerSettings';
import { useSession } from '../hooks/useSession';
import type { CocoSample } from '../services/cocoSamples';
import { serverComputeMedian } from '../services/explain';
import type { ChosenPhoto } from '../services/pickPhoto';
import { summarize } from '../services/sessionSummary';
import { cameraPalette, type } from '../theme/tokens';

type OpenSheet = 'none' | 'source' | 'summary' | 'settings' | 'explainer';

// Room kept under the frozen photo for the result card.
const RESULT_PANEL_RESERVE = 250;
// Height of the top control row, so the photo starts below it.
const TOP_ROW = 52;

export default function DetectScreen(): ReactElement {
  const insets = useSafeAreaInsets();
  const { width, height } = useWindowDimensions();
  const monitor = useNetworkMonitor();
  const session = useSession();
  const budget = useBudget();
  const health = useServerHealth(monitor.recordProbe);
  const server = useServerSettings(health.recheck);
  const capture = usePhotoCapture();
  const scan = useDetectionScan({
    getEstimate: monitor.getEstimate,
    recordOffload: monitor.recordOffload,
    onOutcome: session.add,
  });
  const calibration = useCalibrationRun({ startScan: scan.startScan });
  const [sheet, setSheet] = useState<OpenSheet>('none');
  const [recordOtherPath, setRecordOtherPath] = useState(false);
  const [lastPhotoUri, setLastPhotoUri] = useState<string | null>(null);

  const { recheck } = health;
  const { outcome } = scan;
  // A failed escalation can mean the server just went away; refresh its status.
  useEffect(() => {
    if (outcome?.reason === 'server_failed') void recheck();
  }, [outcome, recheck]);

  const summary = useMemo(() => summarize(session.outcomes), [session.outcomes]);
  const medianCompute = useMemo(() => serverComputeMedian(session.outcomes), [session.outcomes]);

  const busy = scan.phase === 'preparing' || scan.phase === 'running';
  const inResult = scan.phase !== 'idle';

  const { startScan, reset } = scan;
  const runScan = useCallback(
    (photo: ChosenPhoto): void => {
      setLastPhotoUri(photo.uri);
      void startScan(photo, { budgetMs: budget.budgetMs, recordOtherPath });
    },
    [startScan, budget.budgetMs, recordOtherPath],
  );

  const { takePhoto, pickLibraryPhoto } = capture;
  const handleShutter = useCallback(async (): Promise<void> => {
    const photo = await takePhoto();
    if (photo !== null) runScan(photo);
  }, [takePhoto, runScan]);

  const handleSample = useCallback(
    (sample: CocoSample, uri: string): void => {
      setSheet('none');
      runScan({ uri, source: 'sample', sample });
    },
    [runScan],
  );

  const handleLibrary = useCallback(async (): Promise<void> => {
    const photo = await pickLibraryPhoto();
    if (photo === null) return;
    setSheet('none');
    runScan(photo);
  }, [pickLibraryPhoto, runScan]);

  const handleDone = useCallback((): void => {
    setSheet('none');
    reset();
  }, [reset]);

  const { start: startCalibration } = calibration;
  const handleStartCalibration = useCallback(
    (length: number): void => {
      setSheet('none');
      startCalibration(length);
    },
    [startCalibration],
  );

  // The run's scans go through the same state as a manual scan; clear it when the run is closed.
  const { dismiss: dismissCalibration } = calibration;
  const handleCalibrationDone = useCallback((): void => {
    dismissCalibration();
    reset();
  }, [dismissCalibration, reset]);

  const closeSheet = useCallback((): void => setSheet('none'), []);
  const { permission } = capture;
  const cameraGranted = permission?.granted === true;
  const cameraDenied =
    permission !== null && !permission.granted && permission.status !== 'undetermined';

  const frameBounds = {
    width,
    height: Math.max(0, height - insets.top - TOP_ROW - RESULT_PANEL_RESERVE - insets.bottom),
  };

  if (calibration.run !== null) {
    return (
      <CalibrationScreen
        run={calibration.run}
        onStop={calibration.stop}
        onDone={handleCalibrationDone}
      />
    );
  }

  return (
    <View style={styles.root}>
      {cameraGranted ? (
        <CameraView ref={capture.cameraRef} style={styles.fill} facing="back" />
      ) : cameraDenied ? (
        <CameraPermissionNotice
          canAskAgain={permission?.canAskAgain === true}
          onAllow={() => void capture.requestPermission()}
          onOpenSettings={() => void Linking.openSettings()}
        />
      ) : null}

      <View style={[styles.top, { top: insets.top + 8 }]}>
        <SessionCapsule
          scanCount={summary.scanCount}
          phoneShare={summary.phoneShare}
          onPress={() => setSheet('summary')}
        />
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Settings"
          onPress={() => setSheet('settings')}
          style={({ pressed }) => [styles.gear, pressed && styles.pressed]}
        >
          <Text style={styles.gearGlyph}>⚙︎</Text>
        </Pressable>
      </View>

      {scan.modelError !== null ? (
        <Text style={[styles.alert, { top: insets.top + 8 + TOP_ROW }]}>
          On-device model unavailable: {scan.modelError}
        </Text>
      ) : null}
      {capture.notice !== null && sheet !== 'source' ? (
        <Text style={[styles.alert, { top: insets.top + 8 + TOP_ROW }]}>{capture.notice}</Text>
      ) : null}

      <Text style={[styles.hint, { bottom: insets.bottom + 144 }]}>
        {cameraGranted ? 'Tap to detect' : 'Pick a sample or a photo'}
      </Text>
      <View style={[styles.bottom, { paddingBottom: insets.bottom + 24 }]}>
        <LibraryTile
          thumbnailUri={lastPhotoUri}
          disabled={busy}
          onPress={() => setSheet('source')}
        />
        <ShutterButton disabled={busy || !cameraGranted} onPress={() => void handleShutter()} />
        <View style={styles.spacer} />
      </View>

      {inResult && scan.photo !== null ? (
        <View style={styles.result}>
          <View style={{ paddingTop: insets.top + TOP_ROW }}>
            <FrozenFrame
              photoUri={scan.photo.uri}
              prepared={scan.prepared}
              detections={scan.shown}
              boundsWidth={frameBounds.width}
              boundsHeight={frameBounds.height}
            />
          </View>
          <View style={[styles.top, { top: insets.top + 8 }]}>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Close result"
              onPress={handleDone}
              style={({ pressed }) => [styles.close, pressed && styles.pressed]}
            >
              <Text style={styles.closeGlyph}>✕</Text>
            </Pressable>
          </View>
          {busy ? (
            <View style={[styles.detecting, { bottom: insets.bottom + 40 }]}>
              <ActivityIndicator color={cameraPalette.white} />
              <Text style={styles.detectingText}>
                {scan.phase === 'preparing' ? 'Preparing…' : 'Detecting…'}
              </Text>
            </View>
          ) : (
            <ResultPanel
              shown={scan.shown}
              outcome={scan.outcome}
              error={scan.error}
              record={scan.record}
              onExplain={() => setSheet('explainer')}
              onDone={handleDone}
            />
          )}
        </View>
      ) : null}

      <PhotoSourceSheet
        visible={sheet === 'source'}
        onPickSample={handleSample}
        onPickLibrary={() => void handleLibrary()}
        libraryNotice={capture.notice}
        onClose={closeSheet}
      />
      <SessionSummarySheet
        visible={sheet === 'summary'}
        outcomes={session.outcomes}
        onReset={session.reset}
        onClose={closeSheet}
      />
      <SettingsSheet
        visible={sheet === 'settings'}
        budgetMs={budget.budgetMs}
        onBudgetChange={(next) => void budget.setBudget(next)}
        budgetSaveError={budget.saveError}
        getEstimate={monitor.getEstimate}
        modelStatus={monitor.modelStatus}
        health={health}
        server={server}
        recordOtherPath={recordOtherPath}
        onRecordOtherPathChange={setRecordOtherPath}
        onStartCalibration={handleStartCalibration}
        onClose={closeSheet}
      />
      <ExplainerSheet
        visible={sheet === 'explainer'}
        outcome={scan.outcome}
        serverComputeMedianMs={medianCompute}
        onClose={closeSheet}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: cameraPalette.black },
  fill: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 },
  top: {
    position: 'absolute',
    left: 16,
    right: 16,
    zIndex: 5,
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  gear: {
    width: 36,
    height: 36,
    borderRadius: 18,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: cameraPalette.capsule,
  },
  gearGlyph: { fontSize: 17, color: cameraPalette.white },
  close: {
    minWidth: 36,
    height: 32,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: cameraPalette.capsule,
  },
  closeGlyph: { ...type.footnote, fontWeight: '600', color: cameraPalette.white },
  pressed: { opacity: 0.6 },
  alert: {
    ...type.footnote,
    position: 'absolute',
    left: 16,
    right: 16,
    zIndex: 5,
    padding: 10,
    borderRadius: 10,
    overflow: 'hidden',
    color: cameraPalette.white,
    backgroundColor: cameraPalette.red,
  },
  hint: {
    ...type.footnote,
    position: 'absolute',
    left: 0,
    right: 0,
    zIndex: 5,
    textAlign: 'center',
    color: cameraPalette.hint,
  },
  bottom: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
    zIndex: 5,
    paddingTop: 26,
    paddingHorizontal: 34,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  spacer: { width: 44 },
  result: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    zIndex: 8,
    backgroundColor: cameraPalette.black,
  },
  detecting: {
    position: 'absolute',
    alignSelf: 'center',
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: 999,
    backgroundColor: cameraPalette.scrim,
  },
  detectingText: { ...type.footnote, fontWeight: '600', color: cameraPalette.white },
});
