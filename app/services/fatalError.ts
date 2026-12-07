// Holds the first fatal JS error so it can be shown on screen. A release build otherwise
// shows a black screen (or closes) with no message, and there is no debugger to read it from.

export type FatalError = {
  message: string;
  stack: string | null;
  source: 'load' | 'runtime';
};

type Listener = (error: FatalError) => void;

let current: FatalError | null = null;
const listeners = new Set<Listener>();

export function describe(error: unknown, source: FatalError['source']): FatalError {
  if (error instanceof Error) {
    return {
      message: `${error.name}: ${error.message}`,
      stack: error.stack ?? null,
      source,
    };
  }
  return { message: String(error), stack: null, source };
}

export function reportFatal(error: unknown, source: FatalError['source']): void {
  if (current !== null) return; // keep the first one; later errors are usually fallout
  current = describe(error, source);
  for (const listener of listeners) listener(current);
}

export function currentFatal(): FatalError | null {
  return current;
}

export function onFatal(listener: Listener): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

// Test-only.
export function resetFatal(): void {
  current = null;
  listeners.clear();
}
