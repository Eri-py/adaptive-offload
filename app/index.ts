import { createElement, type ComponentType, type ReactElement } from 'react';
import { registerRootComponent } from 'expo';
import AppErrorBoundary from './components/AppErrorBoundary';
import { reportFatal } from './services/fatalError';

// A release build shows nothing when the JS fails at startup, so catch it and show it instead.
// Fatal uncaught errors are shown rather than passed to the default handler, which would close
// the app; non-fatal ones still go to the default handler.
type GlobalErrorUtils = {
  getGlobalHandler: () => (error: unknown, isFatal?: boolean) => void;
  setGlobalHandler: (handler: (error: unknown, isFatal?: boolean) => void) => void;
};
const errorUtils = (globalThis as { ErrorUtils?: GlobalErrorUtils }).ErrorUtils;
if (errorUtils !== undefined) {
  const fallback = errorUtils.getGlobalHandler();
  errorUtils.setGlobalHandler((error, isFatal) => {
    if (isFatal === true) reportFatal(error, 'runtime');
    else fallback(error, isFatal);
  });
}

// Required, not imported, so an error while loading the app's modules (a missing native
// module, a bad bundled asset) is caught here instead of before anything can render.
let App: ComponentType | null = null;
try {
  // eslint-disable-next-line @typescript-eslint/no-require-imports
  App = (require('./App') as { default: ComponentType }).default;
} catch (error) {
  reportFatal(error, 'load');
}

function Root(): ReactElement {
  return createElement(AppErrorBoundary, null, App !== null ? createElement(App) : null);
}

// registerRootComponent calls AppRegistry.registerComponent('main', () => Root) and sets up the
// environment for both Expo Go and native builds.
registerRootComponent(Root);
