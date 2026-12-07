import type { FontVariant } from 'react-native';

// iOS system colors, resolved to literals (apple-ui-mocks ios-tokens.css). The app follows the
// device appearance; the camera chrome is the one exception and keeps its own fixed palette.

export interface Palette {
  label: string;
  labelSecondary: string;
  labelTertiary: string;
  separator: string;
  background: string;
  // The grouped-list inversion: in light the page is darker than its cells; in dark they converge.
  groupedBackground: string;
  groupedSecondary: string;
  groupedTertiary: string;
  fill: string;
  fillTertiary: string;
  fillQuaternary: string;
  // The raised pill of a segmented control.
  segmentSelected: string;
  blue: string;
  green: string;
  orange: string;
  red: string;
  gray3: string;
  white: string;
  shadow: string;
  // Dims the presenting view behind a sheet.
  dim: string;
  tagTint: string;
  tagGood: string;
  tagBad: string;
  tagWarn: string;
}

export const lightPalette: Palette = {
  label: '#000000',
  labelSecondary: 'rgba(60, 60, 67, 0.60)',
  labelTertiary: 'rgba(60, 60, 67, 0.30)',
  separator: 'rgba(60, 60, 67, 0.29)',
  background: '#FFFFFF',
  groupedBackground: '#F2F2F7',
  groupedSecondary: '#FFFFFF',
  groupedTertiary: '#F2F2F7',
  fill: 'rgba(120, 120, 128, 0.20)',
  fillTertiary: 'rgba(118, 118, 128, 0.12)',
  fillQuaternary: 'rgba(116, 116, 128, 0.08)',
  segmentSelected: '#FFFFFF',
  blue: '#007AFF',
  green: '#34C759',
  orange: '#FF9500',
  red: '#FF3B30',
  gray3: '#C7C7CC',
  white: '#FFFFFF',
  shadow: '#000000',
  dim: 'rgba(0, 0, 0, 0.32)',
  tagTint: 'rgba(0, 122, 255, 0.15)',
  tagGood: 'rgba(52, 199, 89, 0.16)',
  tagBad: 'rgba(255, 59, 48, 0.16)',
  tagWarn: 'rgba(255, 149, 0, 0.18)',
};

export const darkPalette: Palette = {
  label: '#FFFFFF',
  labelSecondary: 'rgba(235, 235, 245, 0.60)',
  labelTertiary: 'rgba(235, 235, 245, 0.30)',
  separator: 'rgba(84, 84, 88, 0.65)',
  background: '#000000',
  groupedBackground: '#000000',
  groupedSecondary: '#1C1C1E',
  groupedTertiary: '#2C2C2E',
  fill: 'rgba(120, 120, 128, 0.36)',
  fillTertiary: 'rgba(118, 118, 128, 0.24)',
  fillQuaternary: 'rgba(118, 118, 128, 0.18)',
  segmentSelected: '#636366',
  blue: '#0A84FF',
  green: '#30D158',
  orange: '#FF9F0A',
  red: '#FF453A',
  gray3: '#48484A',
  white: '#FFFFFF',
  shadow: '#000000',
  dim: 'rgba(0, 0, 0, 0.48)',
  tagTint: 'rgba(10, 132, 255, 0.15)',
  tagGood: 'rgba(48, 209, 88, 0.16)',
  tagBad: 'rgba(255, 69, 58, 0.16)',
  tagWarn: 'rgba(255, 159, 10, 0.18)',
};

// Camera chrome is dark whatever the appearance, as the system camera is.
export const cameraPalette = {
  black: '#000000',
  white: '#FFFFFF',
  // Translucent capsules and pills over the frame.
  capsule: 'rgba(0, 0, 0, 0.45)',
  scrim: 'rgba(0, 0, 0, 0.55)',
  hint: 'rgba(255, 255, 255, 0.85)',
  outline: 'rgba(255, 255, 255, 0.9)',
  blue: '#0A84FF',
  green: '#30D158',
  orange: '#FF9F0A',
  red: '#FF453A',
  // One colour per class, cycled by class index, so neighbouring boxes read apart.
  boxes: ['#0A84FF', '#30D158', '#FF9F0A', '#FF453A', '#BF5AF2', '#64D2FF', '#FFD60A', '#FF375F'],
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
