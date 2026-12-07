import type { Detection } from './postprocess';

export type ClassCount = { className: string; count: number };

// Counts by class, most frequent first, ties alphabetical so the order is stable.
export function countByClass(detections: readonly Detection[]): ClassCount[] {
  const counts = new Map<string, number>();
  for (const d of detections) counts.set(d.className, (counts.get(d.className) ?? 0) + 1);
  return [...counts.entries()]
    .map(([className, count]) => ({ className, count }))
    .sort((a, b) => b.count - a.count || a.className.localeCompare(b.className));
}

export function objectsTitle(count: number): string {
  if (count === 0) return 'Nothing found';
  return count === 1 ? '1 object' : `${count} objects`;
}
