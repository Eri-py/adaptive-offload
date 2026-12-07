# Round-trip latency model

Least squares on the calibration scans: measured server round trip against the
ping, the upload size and the idle gap before the request.

## Calibration scans

- Time range: 2026-12-07T15:19:43.915000+00:00 to 2026-12-07T16:51:43.719067+00:00
- Fit scans (earliest 80%): 244
- Test scans (latest 20%): 61

## Coefficients

| Term | Value |
| --- | --- |
| Intercept (ms) | 90.184 |
| Ping (ms per ms) | 0.845 |
| Upload (ms per KB) | 0.924 |
| Idle (ms per s) | 14.464 |

## Test error

Predicted minus measured, on the test scans. The baseline is the ping plus a
fixed allowance. Model predictions are floored at the ping, as the app does.

| Estimate | Median abs (ms) | p90 abs (ms) | Mean signed (ms) |
| --- | --- | --- | --- |
| Model | 108.0 | 192.9 | +54.1 |
| Baseline | 119.9 | 299.9 | -131.9 |

![Predicted vs measured](latency-model-test.png)
