import type { ReactElement } from 'react';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import DetectScreen from './screens/DetectScreen';

export default function App(): ReactElement {
  return (
    <SafeAreaProvider>
      {/* The viewfinder is always dark, so the status bar is always light. */}
      <StatusBar style="light" />
      <DetectScreen />
    </SafeAreaProvider>
  );
}
