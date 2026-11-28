import type { ReactElement, ReactNode } from 'react';
import GroupedSection from './GroupedSection';
import ListRow from './ListRow';
import type { RowTag, Tone } from './ListRow';

export interface DecisionLine {
  label: string;
  value: string;
  tone?: Tone | 'strong';
}

export interface DecisionCardProps {
  // 'Offload', 'On device', 'Offload -> on device'.
  title: string;
  tag: RowTag;
  lines: readonly DecisionLine[];
  footer?: ReactNode;
}

export default function DecisionCard({ title, tag, lines, footer }: DecisionCardProps): ReactElement {
  return (
    <GroupedSection header="Decision" footer={footer}>
      <ListRow isFirst title={title} tag={tag} />
      {lines.map((line) => (
        <ListRow key={line.label} label={line.label} value={line.value} valueTone={line.tone} />
      ))}
    </GroupedSection>
  );
}
