import type { FontVariant } from 'react-native';

// Light-mode values from ui-mocks/final-demo-router.html (:root). The app is pinned to light
// (app.json userInterfaceStyle), so there is deliberately no dark set here.

export const colors = {
  label: '#000000',
  labelSecondary: 'rgba(60, 60, 67, 0.60)',
  labelTertiary: 'rgba(60, 60, 67, 0.30)',
  separator: 'rgba(60, 60, 67, 0.29)',
  background: '#FFFFFF',
  // The grouped-list inversion: the page is darker than its cells.
  groupedBackground: '#F2F2F7',
  groupedSecondary: '#FFFFFF',
  groupedTertiary: '#F2F2F7',
  fill: 'rgba(120, 120, 128, 0.20)',
  fillTertiary: 'rgba(118, 118, 128, 0.12)',
  fillQuaternary: 'rgba(116, 116, 128, 0.08)',
  blue: '#007AFF',
  green: '#34C759',
  orange: '#FF9500',
  red: '#FF3B30',
  white: '#FFFFFF',
  shadow: '#000000',
  // Darkens photo pills so their text reads over any image.
  scrim: 'rgba(0, 0, 0, 0.55)',
  tagTint: 'rgba(0, 122, 255, 0.15)',
  tagGood: 'rgba(52, 199, 89, 0.16)',
  tagBad: 'rgba(255, 59, 48, 0.16)',
  tagWarn: 'rgba(255, 149, 0, 0.18)',
} as const;

// Web tracking is in em; React Native wants points, so each size is multiplied out.
const em = (size: number, tracking: number): number => Math.round(size * tracking * 100) / 100;

export const type = {
  largeTitle: { fontSize: 34, fontWeight: '700', letterSpacing: em(34, -0.03) },
  title2: { fontSize: 22, fontWeight: '600', letterSpacing: em(22, -0.025) },
  // Title and secondary line share this size; weight and colour tell them apart.
  headline: { fontSize: 17, fontWeight: '600', letterSpacing: em(17, -0.022) },
  body: { fontSize: 17, fontWeight: '400', letterSpacing: em(17, -0.022) },
  subheadline: { fontSize: 15, fontWeight: '500', letterSpacing: em(15, -0.01) },
  footnote: { fontSize: 13, fontWeight: '400', letterSpacing: em(13, -0.01), lineHeight: 18 },
  caption2: { fontSize: 11, fontWeight: '600', letterSpacing: 0 },
} as const;

export const metrics = {
  minRowHeight: 44,
  sideMargin: 16,
  cardRadius: 10,
  sectionGap: 35,
  sectionGapTight: 18,
  headerGap: 7,
  hairline: 0.5,
  // Hairlines start at the text, not the card edge.
  separatorInset: 16,
  rowPaddingVertical: 11,
  rowGap: 8,
  segmentedRadius: 9,
  segmentRadius: 7,
  segmentedPadding: 2,
  switchWidth: 51,
  switchHeight: 31,
  buttonHeight: 50,
  buttonRadius: 12,
  tagRadius: 999,
} as const;

// Apply to every numeric value so digits do not jitter as they update.
export const tabularNums: { fontVariant: FontVariant[] } = { fontVariant: ['tabular-nums'] };
