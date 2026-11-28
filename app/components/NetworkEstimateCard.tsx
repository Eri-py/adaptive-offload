import type { ReactElement } from 'react';
import GroupedSection from './GroupedSection';
import ListRow from './ListRow';

export interface NetworkEstimateCardProps {
  // Null before the monitor has produced any estimate.
  predictedMs: number | null;
  ageMs: number | null;
  // What the estimate was built from, e.g. '3 round trips + probe'.
  basis: string;
  // Older than one probe interval, or no samples. Display only; the routing rule ignores it.
  stale: boolean;
}

function formatAge(ageMs: number): string {
  const seconds = Math.round(ageMs / 1000);
  return seconds < 1 ? 'just now' : `${seconds} s ago`;
}

export default function NetworkEstimateCard({ predictedMs, ageMs, basis, stale }: NetworkEstimateCardProps): ReactElement {
  return (
    <GroupedSection
      header="Network estimate"
      footer="Kept by a background monitor and read from cache. Nothing is measured during a scan."
    >
      <ListRow
        isFirst
        label="Predicted offload"
        value={predictedMs === null ? 'No estimate yet' : `${Math.round(predictedMs)} ms`}
        valueTone="strong"
      />
      <ListRow label="Updated" value={ageMs === null ? 'Never' : `${formatAge(ageMs)}${stale ? ' (stale)' : ''}`} />
      <ListRow label="From" value={basis} />
    </GroupedSection>
  );
}
