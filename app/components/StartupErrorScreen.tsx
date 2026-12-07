import type { ReactElement } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import type { FatalError } from '../services/fatalError';

// Core React Native only, so it still renders when a native module is what failed.
export default function StartupErrorScreen({ error }: { error: FatalError }): ReactElement {
  return (
    <View style={styles.root}>
      <ScrollView contentContainerStyle={styles.content}>
        <Text style={styles.title}>
          {error.source === 'load' ? 'The app failed to start' : 'The app hit an error'}
        </Text>
        <Text selectable style={styles.message}>
          {error.message}
        </Text>
        {error.stack !== null ? (
          <Text selectable style={styles.stack}>
            {error.stack}
          </Text>
        ) : null}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: '#000000' },
  content: { paddingTop: 72, paddingHorizontal: 20, paddingBottom: 40 },
  title: {
    color: '#FFFFFF',
    fontSize: 22,
    fontWeight: '700',
    marginBottom: 12,
  },
  message: { color: '#FF6961', fontSize: 16, marginBottom: 16 },
  stack: { color: '#EBEBF5', fontSize: 11, fontFamily: 'Menlo' },
});
