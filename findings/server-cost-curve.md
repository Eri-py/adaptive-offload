# Server cost curve

How much server work the cascade can avoid, and what each step costs in accuracy.

## Setup

- Each threshold is chosen on validation records only, with the shipped rule: the
  fewest escalations whose accuracy stays within the tolerance of always-server.
- Calls avoided and accuracy lost are measured on the test records
  (2476 images). Accuracy lost is always-server minus cascade.
- Random-keep accuracy lost is the accuracy lost by keeping the same share of images
  on the phone at random: calls avoided times (server accuracy minus phone accuracy).
- Phone escalated and objects found come from the real-phone calibration scans
  (305 used, 3 left out).
- The app's shipped threshold (0.8646348714828491) is the 0.01 row and is unchanged.

## Curve

| Tolerance | Threshold | Test calls avoided | Accuracy lost (95% CI) | Random-keep accuracy lost | Server GFLOPs avoided per 1,000 scans | Phone escalated | Phone objects found (95% CI) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0.01 | 0.8646 | 11.6% | 0.89% (0.63-1.19%) | 1.70% | 29,863 | 89.5% | 67.0% (63.7-70.5%) |
| 0.02 | 0.7802 | 22.0% | 1.89% (1.52-2.26%) | 3.24% | 56,907 | 79.7% | 66.5% (63.2-69.9%) |
| 0.03 | 0.7181 | 29.8% | 2.66% (2.22-3.10%) | 4.39% | 77,060 | 71.1% | 65.9% (62.6-69.2%) |
| 0.05 | 0.6406 | 43.6% | 4.21% (3.67-4.75%) | 6.42% | 112,666 | 57.4% | 64.3% (61.0-67.6%) |
| 0.08 | 0.5744 | 59.0% | 6.48% (5.84-7.12%) | 8.69% | 152,554 | 40.0% | 61.5% (58.3-64.8%) |

![Server cost curve](server-cost-curve.png)

## Baselines

- Always phone, test accuracy: 63.31%
- Always server, test accuracy: 78.04%
- Always server, calibration objects found: 67.4% (64.0-70.8%)
- Phone model: 8.85509 GFLOPs per image
- Server model: 258.537 GFLOPs per image

## Regenerate

    python -m analysis.cost.run
