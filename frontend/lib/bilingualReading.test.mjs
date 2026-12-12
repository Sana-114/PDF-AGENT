import assert from "node:assert/strict";
import test from "node:test";
import { readingOrder, readingPosition, readingSpans, wheelTurn } from "./bilingualReading.ts";

const block = (block_id, bbox) => ({ block_id, bbox });
test("long paragraphs stay selected until their bottom and retain progress", () => {
  const spans = readingSpans([block("a", [10, 10, 90, 210]), block("b", [10, 220, 90, 300])], 100);
  assert.deepEqual(readingPosition(spans, 190), { id: "a", progress: .9 });
  assert.deepEqual(readingPosition(spans, 216), { id: "b", progress: 0 });
  assert.equal(readingPosition(spans, 400).progress, 1);
});

test("two columns are independent and share full-width headings", () => {
  const spans = readingSpans([block("title", [10, 10, 90, 20]), block("l", [10, 30, 48, 110]),
    block("r", [53, 30, 92, 130])], 100);
  assert.equal(readingPosition(spans, 15, "right").id, "title");
  assert.equal(readingPosition(spans, 70, "left").id, "l");
  assert.deepEqual(readingPosition(spans, 70, "right"), { id: "r", progress: .4 });
});

test("short lines and missing or malformed coordinates do not create false columns", () => {
  const spans = readingSpans([block("missing", null), block("empty", [2, 0, 4, 0]),
    block("caption", [10, 10, 45, 20]), block("date", [65, 30, 96, 40])], 100);
  assert.equal(spans.length, 2);
  assert.equal(readingPosition(spans, 15, "right").id, "caption");
  assert.equal(readingPosition([], 10), null);
});

test("only a fresh outward wheel gesture can turn a page", () => {
  const bottom = { top: 199.5, max: 200, delta: 120, idleMs: 200, sinceTurnMs: 800 };
  assert.equal(wheelTurn(bottom), 1);
  assert.equal(wheelTurn({ ...bottom, top: 0, delta: -10 }), -1);
  for (const patch of [{ top: 90 }, { idleMs: 40 }, { sinceTurnMs: 100 }, { delta: -1 }]) {
    assert.equal(wheelTurn({ ...bottom, ...patch }), 0);
  }
});

test("a late title precedes both columns and a full-width figure breaks the band", () => {
  const blocks = [block("l1", [10, 30, 48, 50]), block("l2", [10, 51, 48, 60]),
    block("title", [10, 10, 90, 20]), block("r", [53, 30, 92, 60]),
    block("after", [10, 90, 48, 99]), block("figure", [5, 65, 95, 82])];
  const sorted = readingOrder(blocks, readingSpans(blocks, 100));
  assert.deepEqual(sorted.map(b => b.block_id), ["title", "l1", "l2", "r", "figure", "after"]);
});
