import type { ReactElement, ReactNode } from 'react';
import { ActivityIndicator } from 'react-native';
import GroupedSection from './GroupedSection';
import ListRow from './ListRow';

export type Correctness = 'correct' | 'wrong' | 'unknown';

export interface ResultDetailLine {
  label: string;
  value: string;
}

export type ResultOutcome =
  | { status: 'running'; text: string }
  | { status: 'failed'; title: string; reason: string }
  | {
      status: 'done';
      species: string;
      // e.g. 'p = 0.94 · top-2 margin 0.89'
      detail: string;
      correctness: Correctness;
      latencyMs: number;
      // e.g. 'local run alone'
      latencyCaption?: string;
      lines: readonly ResultDetailLine[];
    };

export interface ResultSectionProps {
  // e.g. 'Server · ConvNeXt-Base'
  header: string;
  // 'not-chosen' is the counterfactual: sunken cell, dimmed measurement.
  variant: 'chosen' | 'not-chosen';
  outcome: ResultOutcome;
  footer?: ReactNode;
}

function formatMs(ms: number): string {
  return ms < 10 ? `${ms.toFixed(1)} ms` : `${Math.round(ms).toLocaleString('en-US')} ms`;
}

function renderBody(variant: ResultSectionProps['variant'], outcome: ResultOutcome): ReactElement {
  switch (outcome.status) {
    case 'running':
      return <ListRow isFirst label={outcome.text} trailing={<ActivityIndicator />} />;
    case 'failed':
      return <ListRow isFirst title={outcome.title} titleTone="bad" subtitle={outcome.reason} />;
    case 'done': {
      const titleTone =
        outcome.correctness === 'correct' ? 'good' : outcome.correctness === 'wrong' ? 'bad' : 'default';
      return (
        <>
          <ListRow isFirst title={outcome.species} titleTone={titleTone} subtitle={outcome.detail} />
          <ListRow
            measure={formatMs(outcome.latencyMs)}
            measureDim={variant === 'not-chosen'}
            measureCaption={outcome.latencyCaption}
            tag={
              outcome.correctness === 'unknown'
                ? undefined
                : { label: outcome.correctness, tone: outcome.correctness === 'correct' ? 'good' : 'bad' }
            }
          />
          {outcome.lines.map((line) => (
            <ListRow key={line.label} label={line.label} value={line.value} />
          ))}
        </>
      );
    }
  }
}

export default function ResultSection({ header, variant, outcome, footer }: ResultSectionProps): ReactElement {
  return (
    <GroupedSection header={header} footer={footer} sunken={variant === 'not-chosen'}>
      {renderBody(variant, outcome)}
    </GroupedSection>
  );
}
