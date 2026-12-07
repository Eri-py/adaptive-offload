import type { Detection } from '../../services/postprocess';
import { countByClass, objectsTitle } from '../../services/resultSummary';

const det = (className: string): Detection => ({
  classIndex: 0,
  className,
  confidence: 0.9,
  box: [0, 0, 1, 1],
});

describe('resultSummary', () => {
  it('counts by class, most frequent first', () => {
    expect(countByClass([det('dog'), det('person'), det('person')])).toEqual([
      { className: 'person', count: 2 },
      { className: 'dog', count: 1 },
    ]);
  });

  it('titles the result, with "Nothing found" when empty', () => {
    expect(objectsTitle(0)).toBe('Nothing found');
    expect(objectsTitle(1)).toBe('1 object');
    expect(objectsTitle(3)).toBe('3 objects');
  });
});
