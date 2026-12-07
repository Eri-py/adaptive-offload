# adaptive-offload (app)

The iOS client, built with Expo. It is a real-time object detector built to show an adaptive
on-device/server cascade: the phone runs YOLOv8n on every photo, and only when it is unsure does
the app consider sending the photo to a YOLOv8x server, if the expected round trip fits the
latency budget left after the phone ran.

The first thing on screen is a camera and a shutter. A scan freezes the frame, draws boxes on it
and shows a chip saying where it ran (phone, server, or the phone's answer kept because the
server was too slow). "How did it get this?" opens the story of that one scan, with every figure
labelled by its source (live estimate, measured, sample, test set). The library tile opens the
bundled COCO samples, which have known answers and are the only scans the session summary can
score. Budget, estimate, server address and probe settings live behind the gear button.

The UI follows the device appearance (light and dark); the camera chrome is always dark. The
design is `ui-mocks/final-demo-detection-app.html`.

## Tests

`npm test` runs the Jest suites under `tests/` (cascade rule, scan orchestration, postprocess,
session summary, explainer wording). The native paths (camera, TFLite, image decode) are not
unit tested; they are checked on a device build. Type-check with `npx tsc --noEmit`.

## Needs a dev or preview build

The app uses native modules (`expo-camera`, `react-native-fast-tflite`,
`@shopify/react-native-skia`, `react-native-safe-area-context`), so it does not run in Expo Go.
Build a `development` or `preview` binary with EAS (below) and install it on the iPhone.
Rebuild whenever a native dependency or an `app.json` plugin changes.

## Build profiles

`app/eas.json` has two profiles for the iPhone, for different jobs:

| Profile | Use it for | JS comes from | Works offline |
|---|---|---|---|
| `development` | Day-to-day work on the app (hot reload) | The dev server on your machine | No |
| `preview` | Timings you intend to report | Embedded in the binary | Yes (AC4) |

Report latency numbers from a `preview` build only. A `development` build runs
the Debug configuration with React Native's dev-mode checks on, so its timings
are slower than a real release and aren't representative.

## One-time setup

1. Log in: `npx eas-cli login`
2. Register the iPhone's UDID for internal distribution:
   `npx eas-cli device:create`

## Development build (for iterating)

1. Build and install once: `npx eas-cli build --platform ios --profile development`.
   Only rebuild when native dependencies or `app.json` plugins change; JS and
   UI changes reload over the dev server.
2. Start the dev server from `app/`, then open the dev-client app on the phone
   and connect to it.

The phone must be able to reach the dev server. WSL2 in its default NAT
networking mode is not reachable from other devices on the LAN, so either:

- run `npx expo start --tunnel` (works through any network, slightly slower
  reloads), or
- switch WSL to mirrored networking (`networkingMode=mirrored` under `[wsl2]`
  in `%UserProfile%\.wslconfig`, then `wsl --shutdown`) and allow port 8081
  through the Windows firewall, then run `npx expo start` as usual.

`--tunnel` needs `@expo/ngrok`, which is now a devDependency.

**Tailscale is not a substitute here, despite being the route the server uses.**
Pointing the dev client at the tailnet address
(`REACT_NATIVE_PACKAGER_HOSTNAME=<tailscale-ip> npx expo start`) fails: iOS App
Transport Security blocks cleartext HTTP to Tailscale's CGNAT range
(`100.64.0.0/10`), which iOS does not count as a local network, so Expo's
default `NSAllowsLocalNetworking` exception does not cover it. `--tunnel` works
because ngrok serves HTTPS. Any in-app call to the server over plain HTTP on a
tailnet address needs an ATS exception in `app.json` and a native rebuild.

## Preview build (for timing runs)

1. `npx eas-cli build --platform ios --profile preview`
2. Install it from the link EAS Build prints when the build finishes.

This build is a standalone Release binary with the JS bundle embedded, so it
runs with the phone in airplane mode and needs no dev server.

## On-device acceptance checks

These need a build on a phone, so they are not covered by `npm test`. Use a `preview` build for
anything involving timings.

1. The viewfinder is live on first launch, the camera permission prompt appears once, and
   denying it shows the permission notice while samples and the library still scan.
2. A shutter scan shows boxes on the frozen photo, a chip, and counts by class; "Nothing found"
   appears on an empty result.
3. Scan on each path and check the chip and "How did it get this?" wording: a confident phone
   answer (green), an escalation to the server (blue, budget "None" or a reachable server), and
   the phone's answer kept because the estimate is over budget or missing (orange).
4. A camera or library photo shows "No known answer" in the explainer; a sample shows found of
   known.
5. Dark mode: switch the phone to dark and check every sheet (explainer, summary, samples,
   settings) and the result card.
6. The session capsule and summary update after each scan; Reset clears them.
7. Settings: changing the budget changes the next scan's decision; saving a server address
   re-runs the health check; "Also run the other path" records both paths.
8. With the server stopped, the scan still answers on the phone and the result card notes that
   it was not recorded.
