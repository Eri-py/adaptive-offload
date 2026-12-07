import { parseRoundTripModel, predictRoundTrip } from '../../services/roundTripModel';

const validFile = {
  version: 1,
  model: {
    fitted_at: '2026-12-01T00:00:00Z',
    intercept_ms: 20,
    ping_ms: 1.5,
    upload_kb: 0.25,
    idle_s: 2,
    fit_scans: 80,
    test_scans: 20,
    test: { mae_ms: 12 },
  },
};

describe('parseRoundTripModel', () => {
  it('reads a valid file', () => {
    const { model, reason } = parseRoundTripModel(validFile);
    expect(reason).toBeNull();
    expect(model).toMatchObject({
      fittedAt: '2026-12-01T00:00:00Z',
      interceptMs: 20,
      pingCoef: 1.5,
    });
  });

  it('reports a null model as not fitted', () => {
    const parsed = parseRoundTripModel({ version: 1, model: null });
    expect(parsed.model).toBeNull();
    expect(parsed.reason).toMatch(/No model/);
  });

  it('rejects non-finite numbers and missing fields', () => {
    const bad = { ...validFile, model: { ...validFile.model, idle_s: Number.NaN } };
    expect(parseRoundTripModel(bad).model).toBeNull();
    const { upload_kb: _dropped, ...missing } = validFile.model;
    const parsed = parseRoundTripModel({ version: 1, model: missing });
    expect(parsed.model).toBeNull();
    expect(parsed.reason).toMatch(/upload_kb/);
  });

  it('rejects junk input without throwing', () => {
    expect(parseRoundTripModel(null).model).toBeNull();
    expect(parseRoundTripModel({ version: 2, model: null }).model).toBeNull();
  });
});

describe('predictRoundTrip', () => {
  const model = parseRoundTripModel(validFile).model!;

  it('matches the formula by hand', () => {
    // 20 + 1.5*40 + 0.25*(200000/1000) + 2*(3000/1000) = 20 + 60 + 50 + 6
    expect(predictRoundTrip(model, { pingMs: 40, uploadBytes: 200_000, idleMs: 3000 })).toBeCloseTo(
      136,
    );
  });

  it('never predicts below the ping', () => {
    const low = { ...model, interceptMs: -500 };
    expect(predictRoundTrip(low, { pingMs: 40, uploadBytes: 0, idleMs: 0 })).toBe(40);
  });
});
