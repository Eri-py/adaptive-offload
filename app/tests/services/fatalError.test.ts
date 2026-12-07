import {
  currentFatal,
  describe as describeError,
  onFatal,
  reportFatal,
  resetFatal,
} from '../../services/fatalError';

afterEach(() => resetFatal());

describe('fatalError', () => {
  it('keeps the first error and tells listeners once', () => {
    const seen: string[] = [];
    onFatal((error) => seen.push(error.message));

    reportFatal(new TypeError('first'), 'load');
    reportFatal(new Error('second'), 'runtime');

    expect(currentFatal()?.message).toBe('TypeError: first');
    expect(currentFatal()?.source).toBe('load');
    expect(seen).toEqual(['TypeError: first']);
  });

  it('describes non-Error values without a stack', () => {
    expect(describeError('boom', 'runtime')).toEqual({
      message: 'boom',
      stack: null,
      source: 'runtime',
    });
  });

  it('stops notifying after unsubscribe', () => {
    const seen: string[] = [];
    const unsubscribe = onFatal((error) => seen.push(error.message));
    unsubscribe();
    reportFatal(new Error('x'), 'runtime');
    expect(seen).toEqual([]);
  });
});
