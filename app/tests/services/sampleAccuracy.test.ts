import { postprocess } from '../../services/postprocess';
import { countFound } from '../../services/sampleAccuracy';
import { classNames } from '../../services/detectionConfig';
import samples from '../../assets/coco-samples/samples.json';
import reference from '../fixtures/detection-reference.json';

const ANCHORS = 8400;

describe('countFound', () => {
  it.each(reference.map((entry) => [entry.file, entry]))(
    'matches the reference for %s',
    (_, entry) => {
      const raw = new Float32Array((4 + classNames.length) * ANCHORS);
      for (const { index, values } of entry.columns) {
        values.forEach((value, row) => {
          raw[row * ANCHORS + index] = value;
        });
      }
      const detections = postprocess(raw, entry.width, entry.height, entry.pads);
      const sample = samples.find((s) => s.file === entry.file);
      if (!sample) throw new Error(`no sample for ${entry.file}`);

      expect(countFound(detections, sample.ground_truth as never)).toEqual({
        found: entry.found,
        known: entry.known,
      });
    },
  );

  it('returns zeros for empty ground truth', () => {
    expect(countFound([], [])).toEqual({ found: 0, known: 0 });
  });

  it('requires the same class', () => {
    const detection = {
      classIndex: 0,
      className: 'person',
      confidence: 0.9,
      box: [0, 0, 10, 10] as [number, number, number, number],
    };
    expect(countFound([detection], [{ class_name: 'dog', box: [0, 0, 10, 10] }])).toEqual({
      found: 0,
      known: 1,
    });
  });
});
