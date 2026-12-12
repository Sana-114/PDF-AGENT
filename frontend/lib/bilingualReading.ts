export type Column = "left" | "right";
type Span = { id: string; top: number; bottom: number; column?: Column };

export function readingSpans(segments: { block_id: string; bbox: number[] | null }[], width: number) {
  const spans: Span[] = [];
  for (const { block_id: id, bbox } of segments) {
    if (!bbox || bbox.length !== 4 || !bbox.every(Number.isFinite)) continue;
    const [x, top, right, bottom] = bbox;
    if (right <= x || bottom <= top) continue;
    const column = right <= width * .51 ? "left" : x >= width * .49 ? "right" : undefined;
    spans.push({ id, top, bottom, column });
  }
  // A short line or an indented heading alone doesn't establish two columns.
  const split = spans.some(a => a.column === "left" && spans.some(b => b.column === "right"
    && Math.min(a.bottom, b.bottom) > Math.max(a.top, b.top)));
  if (!split) for (const span of spans) delete span.column;
  return spans;
}

// Full-width blocks delimit bands. Within each band finish the left
// column before starting the right. Preserve unknown positions in place.
export function readingOrder<T extends { block_id: string }>(segments: T[], spans: Span[]) {
  if (!spans.some(span => span.column)) return segments;
  const byId = new Map(segments.map(item => [item.block_id, item]));
  const order: Span[] = [];
  const band: Span[] = [];
  const flush = () => {
    order.push(...band.filter(item => item.column === "left"),
      ...band.filter(item => item.column === "right"));
    band.length = 0;
  };
  for (const span of [...spans].sort((a, b) => a.top - b.top)) {
    if (span.column) band.push(span);
    else {
      flush();
      order.push(span);
    }
  }
  flush();
  const positioned = new Set(order.map(item => item.id));
  let next = 0;
  return segments.map(item => positioned.has(item.block_id) ? byId.get(order[next++].id)! : item);
}

export function readingPosition(spans: Span[], y: number, column?: Column) {
  let nearest: Span | undefined;
  let distance = Infinity;
  for (const span of spans) {
    if (column && span.column && column !== span.column) continue;
    if (!(span.bottom > span.top)) continue;
    const gap = Math.max(span.top - y, y - span.bottom, 0);
    if (gap < distance) {
      distance = gap;
      nearest = span;
    }
  }
  if (!nearest) return null;
  const progress = (y - nearest.top) / (nearest.bottom - nearest.top);
  return { id: nearest.id, progress: Math.max(0, Math.min(1, progress)) };
}

// Require a fresh wheel gesture at the edge. A trackpad's momentum must not
// start translating more pages after a turn, even if the page fits the pane.
export function wheelTurn(event: {
  top: number; max: number; delta: number; idleMs: number; sinceTurnMs: number;
}) {
  if (event.idleMs < 150 || event.sinceTurnMs < 650) return 0;
  if (event.delta > 0 && event.top >= event.max - 1) return 1;
  if (event.delta < 0 && event.top <= 1) return -1;
  return 0;
}
