import test from "node:test";
import assert from "node:assert/strict";
import { citedSources } from "./evidenceTrace.ts";

test("only this answer's citations resolve, in first citation order", () => {
  const evidence = ["E1", "E2", "E3"].map(evidence_id => ({ evidence_id }));
  const result = citedSources([{ evidence_ids: ["E2", "E1"] }, { evidence_ids: ["E2"] }], evidence);
  assert.equal(result.linked, 2);
  assert.deepEqual(result.sources, [evidence[1], evidence[0]]);
});

test("missing, empty, partial or ambiguous references do not count as complete", () => {
  const one = { evidence_id: "E1" };
  const two = { evidence_id: "E2" };
  const claims = [[], ["E1"], ["E2", "E999"]].map(evidence_ids => ({ evidence_ids }));
  assert.deepEqual(citedSources(claims, [one, one, two]), { linked: 0, sources: [two] });
  assert.deepEqual(citedSources([], [one]), { linked: 0, sources: [] });
});
