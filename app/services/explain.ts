// Pure: turns one scan outcome into the sentences and rows the explainer sheet shows. No React and
// no native imports, so the wording is testable. Every figure says where it came from.
import { phoneGflops, serverGflops, testAccuracyGivenUp } from './detectionConfig';
import { phoneMsOf } from './detectionScanRecord';
import type { ScanOutcome } from './detectionScanRecord';
import { median } from './sessionSummary';

// 'live estimate' is the network monitor's guess, 'measured' a timed server run, 'sample' a score
// against a bundled photo's known answer, 'test set' the held-out result frozen in spec 05.
export type SourceKind =
  'live estimate' | 'measured' | 'sample' | 'test set' | 'camera' | 'library';

export type Tone = 'phone' | 'server' | 'kept';

export type TextSegment = { text: string; strong?: boolean };

export type StageRow = {
  stage: 'phone' | 'server' | 'total';
  label: string;
  value: string;
  // A stage that did not produce the answer is drawn struck through: what did NOT run is the point.
  skipped: boolean;
  strong: boolean;
};

export type ExplainRow = {
  label: string;
  value: string;
  source: SourceKind | null;
  strong: boolean;
};

export type ExplainSection = { title: string; rows: ExplainRow[]; footer: string | null };

export type Explanation = {
  tone: Tone;
  kicker: string;
  headline: string;
  sentence: TextSegment[];
  stages: StageRow[];
  stagesFooter: string | null;
  // Savings and costs carry equal weight; a sheet that shows only savings is an advert.
  sections: ExplainSection[];
};

export type RouteChipContent = { tone: Tone; label: string };

const plain = (text: string): TextSegment => ({ text });
const num = (text: string): TextSegment => ({ text, strong: true });

export function formatMs(ms: number): string {
  return `${Math.round(ms).toLocaleString('en-US')} ms`;
}

function formatKb(bytes: number): string {
  return `${Math.round(bytes / 1024).toLocaleString('en-US')} KB`;
}

function formatGflops(value: number): string {
  return `${value.toFixed(1)} GFLOPs`;
}

// Two decimals, but a third when rounding would make "0.862 under 0.865" read as "0.86 under 0.86".
function scorePair(score: number, threshold: number): [string, string] {
  const two: [string, string] = [score.toFixed(2), threshold.toFixed(2)];
  return two[0] === two[1] ? [score.toFixed(3), threshold.toFixed(3)] : two;
}

function row(
  label: string,
  value: string,
  source: SourceKind | null = null,
  strong = false,
): ExplainRow {
  return { label, value, source, strong };
}

// The median of every server compute time measured this session, for the "GPU time" figure.
export function serverComputeMedian(outcomes: readonly ScanOutcome[]): number | null {
  return median(outcomes.flatMap((o) => (o.server ? [o.server.computeMs] : [])));
}

export function routeChip(outcome: ScanOutcome): RouteChipContent {
  if (outcome.path === 'phone') {
    return { tone: 'phone', label: `On phone · ${formatMs(phoneMsOf(outcome.phone))}` };
  }
  if (outcome.path === 'server') {
    return { tone: 'server', label: `Server · ${formatMs(outcome.totalWaitMs)}` };
  }
  const why: Record<string, string> = {
    over_budget: 'server too slow',
    no_estimate: 'no estimate',
    server_failed: 'server failed',
  };
  return { tone: 'kept', label: `On phone · ${why[outcome.reason] ?? 'kept'}` };
}

function unsureLead(outcome: ScanOutcome): TextSegment[] {
  const [score, bar] = scorePair(outcome.imageScore, outcome.threshold);
  return [
    plain('Its confidence was '),
    num(score),
    plain(', under the '),
    num(bar),
    plain(' bar. '),
  ];
}

// "the 169 ms left of your 200 ms budget": the estimate is judged against what the phone left over.
function budgetLeft(outcome: ScanOutcome): TextSegment[] {
  const left = outcome.cascade.remainingBudgetMs;
  if (outcome.budgetMs === null || left === null) return [];
  return [
    num(formatMs(Math.max(0, left))),
    plain(' left of your '),
    num(formatMs(outcome.budgetMs)),
    plain(' budget'),
  ];
}

function estimateText(outcome: ScanOutcome): TextSegment {
  return num(outcome.predictedRoundTripMs === null ? '' : formatMs(outcome.predictedRoundTripMs));
}

function sentenceFor(outcome: ScanOutcome): { headline: string; sentence: TextSegment[] } {
  const { path, reason } = outcome;
  if (path === 'phone') {
    const [score, bar] = scorePair(outcome.imageScore, outcome.threshold);
    return {
      headline: 'The phone was sure enough.',
      sentence: [
        plain('Its confidence was '),
        num(score),
        plain(', above the '),
        num(bar),
        plain(' bar, so the photo never left the device.'),
      ],
    };
  }
  if (path === 'server') {
    if (reason === 'no_budget') {
      return {
        headline: "The phone wasn't sure, and nothing limited the wait.",
        sentence: [
          ...unsureLead(outcome),
          plain('You have no budget set, so the photo was sent to the server.'),
        ],
      };
    }
    return {
      headline: "The phone wasn't sure, and there was time.",
      sentence: [
        ...unsureLead(outcome),
        plain('The network estimate, '),
        estimateText(outcome),
        plain(', fit the '),
        ...budgetLeft(outcome),
        plain('.'),
      ],
    };
  }
  if (reason === 'no_estimate') {
    return {
      headline: "The phone wasn't sure, and the network was unknown.",
      sentence: [
        ...unsureLead(outcome),
        plain('There was no network estimate yet, so the app could not tell the server would '),
        plain('answer within the '),
        ...budgetLeft(outcome),
        plain('.'),
      ],
    };
  }
  if (reason === 'server_failed') {
    const sent =
      outcome.budgetMs === null
        ? [plain('You have no budget set, so the photo was sent')]
        : [
            plain('The estimate, '),
            estimateText(outcome),
            plain(', fit the '),
            ...budgetLeft(outcome),
          ];
    return {
      headline: "The server didn't answer.",
      sentence: [
        ...unsureLead(outcome),
        ...sent,
        plain(', but the call failed, so the phone answer was kept.'),
      ],
    };
  }
  const left = outcome.cascade.remainingBudgetMs ?? 0;
  return {
    headline: "The phone wasn't sure, but the server was too far.",
    sentence: [
      ...unsureLead(outcome),
      plain('The round trip estimate, '),
      estimateText(outcome),
      ...(left > 0 || outcome.budgetMs === null
        ? [plain(', was over the '), ...budgetLeft(outcome), plain('.')]
        : [
            plain(', could not fit: the phone used all of your '),
            num(formatMs(outcome.budgetMs)),
            plain(' budget.'),
          ]),
    ],
  };
}

function kickerFor(path: ScanOutcome['path']): { tone: Tone; kicker: string } {
  if (path === 'phone') return { tone: 'phone', kicker: 'Answered on your phone' };
  if (path === 'server') return { tone: 'server', kicker: 'Sent to the server' };
  return { tone: 'kept', kicker: "Kept the phone's answer" };
}

function skippedReason(outcome: ScanOutcome): string {
  if (outcome.path === 'phone') return 'not needed';
  if (outcome.reason === 'server_failed') {
    return `failed: ${outcome.escalationFailure?.kind ?? 'unknown'}`;
  }
  if (outcome.reason === 'no_estimate') return 'no estimate';
  const left = outcome.cascade.remainingBudgetMs ?? 0;
  if (left <= 0 || outcome.predictedRoundTripMs === null) return 'no time left';
  return `${Math.round(outcome.predictedRoundTripMs)} > ${Math.round(left)} ms`;
}

function stagesFor(outcome: ScanOutcome): { rows: StageRow[]; footer: string | null } {
  const phoneMs = phoneMsOf(outcome.phone);
  const rows: StageRow[] = [
    {
      stage: 'phone',
      label: 'YOLOv8n on phone',
      value: formatMs(phoneMs),
      skipped: false,
      strong: outcome.path !== 'server',
    },
  ];
  if (outcome.path === 'server' && outcome.server) {
    rows.push({
      stage: 'server',
      label: 'YOLOv8x on server',
      value: formatMs(outcome.server.roundTripMs),
      skipped: false,
      strong: true,
    });
    rows.push({
      stage: 'total',
      label: 'Total',
      value: formatMs(outcome.totalWaitMs),
      skipped: false,
      strong: true,
    });
    return {
      rows,
      footer: `Server time includes the round trip. Of it, ${formatMs(outcome.server.computeMs)} was GPU compute.`,
    };
  }
  rows.push({
    stage: 'server',
    label: 'YOLOv8x on server',
    value: skippedReason(outcome),
    skipped: true,
    strong: false,
  });
  // The other-path switch runs the server after the answer; say so rather than imply it never ran.
  const footer =
    outcome.server?.role === 'other_path'
      ? `For the record the server also ran afterwards: ${formatMs(outcome.server.roundTripMs)} round trip. It did not change the answer.`
      : null;
  return { rows, footer };
}

// Found-of-known rows for a scored sample (both models side by side where both ran); a camera or
// library photo has no ground truth and says so under its own source tag.
function foundRows(outcome: ScanOutcome): ExplainRow[] {
  const { known, phone, server } = outcome;
  if (known === null) {
    const source: SourceKind = outcome.photoSource === 'camera' ? 'camera' : 'library';
    return [row('This photo', 'No known answer', source)];
  }
  const found = (n: number | null): string => `${n ?? 0} of ${known} found`;
  if (server !== null && server.found !== null) {
    const serverShown = outcome.path === 'server';
    return [
      row('Phone found', found(phone.found), 'sample', !serverShown),
      row('Server found', found(server.found), 'sample', serverShown),
    ];
  }
  return [row('This photo', found(phone.found), 'sample')];
}

function savedSection(outcome: ScanOutcome, serverComputeMedianMs: number | null): ExplainSection {
  const ratio = Math.round(serverGflops / phoneGflops);
  return {
    title: 'What it saved',
    rows: [
      row(
        'Round trip',
        outcome.predictedRoundTripMs === null
          ? 'No estimate'
          : formatMs(outcome.predictedRoundTripMs),
        'live estimate',
        outcome.predictedRoundTripMs !== null,
      ),
      row(
        'Server GPU time',
        serverComputeMedianMs === null ? 'Not yet measured' : formatMs(serverComputeMedianMs),
        'measured',
        serverComputeMedianMs !== null,
      ),
      row('Server compute', formatGflops(serverGflops), null, true),
      row('Photo uploaded', '0 KB', null, true),
    ],
    footer: `The phone spent ${formatGflops(phoneGflops)}, about 1/${ratio} of the server's.`,
  };
}

function phoneCostSection(outcome: ScanOutcome): ExplainSection {
  const { value, ciLow, ciHigh } = testAccuracyGivenUp;
  const pts = (x: number): string => (x * 100).toFixed(1);
  return {
    title: 'What it cost',
    rows: [...foundRows(outcome), row('Typical, at this bar', `−${pts(value)} pts`, 'test set')],
    footer:
      'Answering on the phone is slightly less accurate on average. The bar was chosen on ' +
      `held-out validation photos and frozen before testing; on the test set the loss was ` +
      `between ${pts(ciLow)} and ${pts(ciHigh)} points.`,
  };
}

function escalatedSections(outcome: ScanOutcome): ExplainSection[] {
  const phoneMs = phoneMsOf(outcome.phone);
  return [
    {
      title: 'What it cost',
      rows: [
        row('Phone ran first, then discarded', `+${formatMs(phoneMs)}`, 'measured', true),
        row('Server compute', formatGflops(serverGflops)),
        row('Photo uploaded', formatKb(outcome.payloadBytes)),
      ],
      footer:
        `Sending straight to the server would have been ${formatMs(phoneMs)} faster. That is ` +
        'the price of asking the phone first, and it is paid only on photos like this one.',
    },
    { title: 'What it bought', rows: foundRows(outcome), footer: null },
  ];
}

function keptSection(outcome: ScanOutcome): ExplainSection {
  const rows = foundRows(outcome);
  if (outcome.reason === 'server_failed') {
    const lost = Math.max(0, outcome.totalWaitMs - phoneMsOf(outcome.phone));
    rows.unshift(row('Waited on the failed call', `+${formatMs(lost)}`, 'measured', true));
  }
  return {
    title: 'What it cost',
    rows,
    footer: "The phone's answer was kept, so this photo did not get the server's second look.",
  };
}

export function explain(outcome: ScanOutcome, serverComputeMedianMs: number | null): Explanation {
  const { tone, kicker } = kickerFor(outcome.path);
  const { headline, sentence } = sentenceFor(outcome);
  const stages = stagesFor(outcome);
  let sections: ExplainSection[];
  if (outcome.path === 'phone') {
    sections = [savedSection(outcome, serverComputeMedianMs), phoneCostSection(outcome)];
  } else if (outcome.path === 'server') {
    sections = escalatedSections(outcome);
  } else {
    sections = [keptSection(outcome)];
  }
  return {
    tone,
    kicker,
    headline,
    sentence,
    stages: stages.rows,
    stagesFooter: stages.footer,
    sections,
  };
}
