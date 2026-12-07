import { useColorScheme } from 'react-native';
import { darkPalette, lightPalette } from './tokens';
import type { Palette } from './tokens';

// The palette for the device appearance; an unknown scheme reads as light.
export function useTheme(): Palette {
  return useColorScheme() === 'dark' ? darkPalette : lightPalette;
}
