import { useMemo } from 'react';
import type { ReactElement, ReactNode } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { metrics, type } from '../theme/tokens';
import type { Palette } from '../theme/tokens';
import { useTheme } from '../theme/useTheme';

export interface SheetFrameProps {
  visible: boolean;
  title: string;
  // The bold action at the right ("Done"), or "Cancel" style when `closeIsPlain`.
  closeLabel?: string;
  closeIsPlain?: boolean;
  // An optional plain action at the left, e.g. "Reset".
  leftLabel?: string;
  onLeft?: () => void;
  onClose: () => void;
  children: ReactNode;
}

// The system page sheet (native grabber, detents and swipe-down), with an inline nav bar. It
// follows the device appearance through the theme.
export default function SheetFrame({
  visible,
  title,
  closeLabel = 'Done',
  closeIsPlain = false,
  leftLabel,
  onLeft,
  onClose,
  children,
}: SheetFrameProps): ReactElement {
  const theme = useTheme();
  const styles = useMemo(() => createStyles(theme), [theme]);
  return (
    <Modal
      visible={visible}
      animationType="slide"
      presentationStyle="pageSheet"
      onRequestClose={onClose}
    >
      <View style={styles.root}>
        <View style={styles.bar}>
          {leftLabel !== undefined ? (
            <Pressable accessibilityRole="button" onPress={onLeft} style={styles.barButton}>
              <Text style={styles.barText}>{leftLabel}</Text>
            </Pressable>
          ) : (
            <View style={styles.barButton} />
          )}
          <Text style={styles.title} numberOfLines={1}>
            {title}
          </Text>
          <Pressable accessibilityRole="button" onPress={onClose} style={styles.barButton}>
            <Text style={[styles.barText, !closeIsPlain && styles.barTextStrong]}>
              {closeLabel}
            </Text>
          </Pressable>
        </View>
        <ScrollView
          contentContainerStyle={styles.body}
          keyboardShouldPersistTaps="handled"
          automaticallyAdjustKeyboardInsets
          showsVerticalScrollIndicator={false}
        >
          {children}
        </ScrollView>
      </View>
    </Modal>
  );
}

const createStyles = (theme: Palette) =>
  StyleSheet.create({
    root: { flex: 1, backgroundColor: theme.groupedBackground },
    bar: {
      height: 56,
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'space-between',
      paddingTop: 8,
      paddingHorizontal: 8,
    },
    barButton: {
      minWidth: 70,
      minHeight: metrics.minRowHeight,
      justifyContent: 'center',
      padding: 8,
    },
    barText: { ...type.body, color: theme.blue, textAlign: 'center' },
    barTextStrong: { fontWeight: '600' },
    title: { ...type.headline, color: theme.label, flexShrink: 1 },
    body: { paddingTop: 10, paddingBottom: 34 },
  });
