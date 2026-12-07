import detection from '../../assets/models/detection.json';
import {
  classNames,
  phoneGflops,
  serverGflops,
  testAccuracyGivenUp,
  threshold,
} from '../../services/detectionConfig';

describe('detectionConfig', () => {
  it('exports the threshold stored in detection.json', () => {
    expect(threshold).toBe(detection.cascade.threshold);
  });

  it('exports the test accuracy given up with its interval', () => {
    expect(testAccuracyGivenUp.value).toBe(detection.cascade.test.accuracy_given_up);
    expect(testAccuracyGivenUp.ciLow).toBeLessThan(testAccuracyGivenUp.value);
    expect(testAccuracyGivenUp.ciHigh).toBeGreaterThan(testAccuracyGivenUp.value);
  });

  it('exports model costs and class names', () => {
    expect(phoneGflops).toBe(detection.models.yolov8n.gflops);
    expect(serverGflops).toBe(detection.models.yolov8x.gflops);
    expect(classNames).toHaveLength(80);
  });

  it.each(['threshold', 'test'])('throws when cascade.%s is missing', (key) => {
    const broken = { ...detection, cascade: { ...detection.cascade, [key]: undefined } };
    jest.resetModules();
    jest.doMock('../../assets/models/detection.json', () => broken);
    expect(() => require('../../services/detectionConfig')).toThrow(`cascade.${key}`);
    jest.dontMock('../../assets/models/detection.json');
  });
});
