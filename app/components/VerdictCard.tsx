import type { ReactElement, ReactNode } from 'react';
import GroupedSection from './GroupedSection';
import ListRow from './ListRow';

export interface Verdict {
  right: boolean;
  // Appended after 'No', e.g. 'by 69 ms'.
  detail?: string;
}

export interface VerdictCardProps {
  latency: Verdict;
  // Absent when the species is unknown, so there is no ground truth to judge against.
  accuracy: Verdict | null;
  // Optional third line, e.g. { label: 'Both fit the budget', value: 'accuracy decides' }.
  note?: { label: string; value: string };
  footer?: ReactNode;
}

function verdictText(verdict: Verdict): string {
  if (verdict.right) return 'Yes';
  return verdict.detail === undefined ? 'No' : `No, ${verdict.detail}`;
}

export default function VerdictCard({ latency, accuracy, note, footer }: VerdictCardProps): ReactElement {
  return (
    <GroupedSection header="Was the decision right?" footer={footer}>
      {accuracy === null ? null : (
        <ListRow isFirst label="On accuracy" value={verdictText(accuracy)} valueTone={accuracy.right ? 'good' : 'bad'} />
      )}
      <ListRow
        isFirst={accuracy === null}
        label="On latency"
        value={verdictText(latency)}
        valueTone={latency.right ? 'good' : 'bad'}
      />
      {note === undefined ? null : <ListRow label={note.label} value={note.value} />}
    </GroupedSection>
  );
}
