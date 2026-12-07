import { Component, type ReactNode } from 'react';
import { currentFatal, onFatal, reportFatal, type FatalError } from '../services/fatalError';
import StartupErrorScreen from './StartupErrorScreen';

type Props = { children: ReactNode };
type State = { error: FatalError | null };

// Shows the first fatal error (a module that failed to load, a render error, or an uncaught
// error reported by the global handler) instead of a blank screen.
export default class AppErrorBoundary extends Component<Props, State> {
  state: State = { error: currentFatal() };

  private unsubscribe: (() => void) | null = null;

  static getDerivedStateFromError(): null {
    return null; // componentDidCatch records it through reportFatal
  }

  componentDidMount(): void {
    this.unsubscribe = onFatal((error) => this.setState({ error }));
    const existing = currentFatal();
    if (existing !== null && this.state.error === null) this.setState({ error: existing });
  }

  componentWillUnmount(): void {
    this.unsubscribe?.();
  }

  componentDidCatch(error: unknown): void {
    reportFatal(error, 'runtime');
  }

  render(): ReactNode {
    if (this.state.error !== null) return <StartupErrorScreen error={this.state.error} />;
    return this.props.children;
  }
}
