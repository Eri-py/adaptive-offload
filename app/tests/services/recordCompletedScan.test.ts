import type { DetectionScanResult } from '../../services/detectionScanClient';
import type { ScanOutcome } from '../../services/detectionScanRecord';
import { recordCompletedScan } from '../../services/recordCompletedScan';

const outcome = { id: 'scan-1' } as unknown as ScanOutcome;
const failure = { message: 'timeout' } as never;

describe('recordCompletedScan', () => {
  it('adds the outcome to the session, then posts it once', async () => {
    const calls: string[] = [];
    const status = await recordCompletedScan(outcome, {
      onOutcome: () => calls.push('session'),
      post: async () => {
        calls.push('post');
        return { sent: true, id: 'r1' };
      },
      beforePost: async () => {
        calls.push('paint');
      },
    });
    expect(calls).toEqual(['session', 'paint', 'post']);
    expect(status).toEqual({ status: 'sent', id: 'r1' });
  });

  it('reports a dropped record when the server refuses it', async () => {
    const result: DetectionScanResult = { sent: false, reason: 'timeout', failure };
    const status = await recordCompletedScan(outcome, {
      onOutcome: jest.fn(),
      post: async () => result,
    });
    expect(status).toEqual({ status: 'dropped', reason: 'timeout' });
  });

  it('does not throw when the post rejects, and still counted the scan', async () => {
    const onOutcome = jest.fn();
    const status = await recordCompletedScan(outcome, {
      onOutcome,
      post: async () => {
        throw new Error('boom');
      },
    });
    expect(onOutcome).toHaveBeenCalledTimes(1);
    expect(status.status).toBe('dropped');
  });

  it('still posts when the session add throws', async () => {
    const post = jest.fn(async (): Promise<DetectionScanResult> => ({ sent: true, id: 'r2' }));
    jest.spyOn(console, 'warn').mockImplementation(() => undefined);
    const status = await recordCompletedScan(outcome, {
      onOutcome: () => {
        throw new Error('bad');
      },
      post,
    });
    expect(post).toHaveBeenCalledTimes(1);
    expect(status).toEqual({ status: 'sent', id: 'r2' });
  });
});
