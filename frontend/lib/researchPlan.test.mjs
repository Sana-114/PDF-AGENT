import assert from "node:assert/strict";
import test from "node:test";
import { buildPlan, planMarkdown } from "./researchPlan.ts";

const library = ["a", "b"].map(id => ({
  id, title: "Paper " + id, status: "ready", arxiv_id: id === "a" ? "2106.09685" : null,
}));
const a = { document_id: "a", evidence_id: "D1A", page_number: 3, quote: "First statement." };
const b = { document_id: "b", evidence_id: "D1B", page_number: 6, quote: "Second statement." };
const selection = {
  matches: [{ terms: ["LoRA"], source: { ...b, evidence_id: "P2" } }],
  skipped_versions: [],
  contrasts: [{
    topic: "LoRA", explanation: "Compare baselines.",
    sides: [{ position: "A", source: a }, { position: "B", source: b }],
  }],
  directions: [],
  preview: { evidence_ids: ["D1A", "D1B"] },
};
const report = {
  status: "checked", findings: [{ evidence_id: "D1B", relation: "counterexample", reason: "Contradicted." }],
  missing_scope: [], scope_excluded: 0, withheld: 0,
};
const check = { claim: "My claim", report, busy: false };
const fields = { contribution: "", comparison: "Compare two groups", controls: "", measurement: "", rejection: "" };

function make(result = selection, state = check, protocol = fields) {
  return buildPlan("My topic", ["a", "b"], library, result, state, protocol);
}

test("shared quotations have stable numbers and paper/page references", () => {
  const plan = make();
  const doc = planMarkdown(plan);
  assert.equal(plan.sources.length, 2);
  assert.equal((doc.match(/Second statement\./g) ?? []).length, 1);
  assert.match(doc, /Contradicted\. \[2\]/);
  assert.match(doc, /arXiv 2106\.09685 · PDF 第 3 页/);
  assert.match(doc, /Paper b · PDF 第 6 页/);
  assert.match(doc, /优先复现反例/);
  assert.match(doc, /Compare two groups/);
  assert.ok(plan.sections.flatMap(s => s.lines).flatMap(l => l.refs).every(n => plan.sources[n - 1]));
});

test("busy checks, stale sources and findings outside the preview cannot export", () => {
  assert.equal(make(selection, { ...check, busy: true }), null);
  assert.equal(make({ ...selection, skipped_versions: ["b"] }), null);
  assert.equal(make({ ...selection, preview: { evidence_ids: ["D1A"] } }), null);
  assert.equal(make({ ...selection, matches: [], contrasts: [] }), null);
  assert.equal(make({ ...selection, matches: [{ terms: ["x"], source: { ...b, document_id: "external" } }] }), null);
});

test("unreviewed and withheld results cannot produce a claimed finding", () => {
  for (const status of ["unavailable", "insufficient"]) {
    const text = planMarkdown(make(selection, { ...check, report: { ...report, status } }));
    assert.doesNotMatch(text, /Contradicted|优先复现反例/);
  }
  const withheld = planMarkdown(make(selection, { ...check,
    report: { ...report, findings: [], missing_scope: ["SQuAD"], withheld: 1 },
  }));
  assert.match(withheld, /SQuAD/);
  assert.match(withheld, /复核暂缓 1 条/);
  assert.doesNotMatch(withheld, /Contradicted/);
  const edited = planMarkdown(make(selection, { claim: "New premise", report: null, busy: false }));
  assert.match(edited, /New premise/);
  assert.doesNotMatch(edited, /My claim|Contradicted/);
});

test("closed future work stays excluded and unresolved plans keep source and progress", () => {
  const directions = ["confirmed_addressed", "evidence_addressed", "possibly_addressed"].map(status => ({
    status, source: { ...a, quote: "Plan " + status }, progress: [{ ...b, quote: "Later progress" }],
  }));
  const text = planMarkdown(make({ ...selection, directions }));
  assert.doesNotMatch(text, /Plan confirmed|Plan evidence/);
  assert.match(text, /Plan possibly/);
  assert.match(text, /Later progress/);
});

test("editor input and PDF text cannot insert headings, HTML or remote images", () => {
  const unsafe = "x\n\n# Evil <script> ![img](https://example.invalid/pic)";
  const text = planMarkdown(make({ ...selection,
    matches: [{ source: { ...a, quote: unsafe }, terms: ["x"] }],
  }, check, { ...fields, contribution: unsafe }));
  assert.doesNotMatch(text, /\n# Evil|<script>|!\[img\]/);
  assert.equal((text.match(/&lt;script&gt;/g) ?? []).length, 2);
});

test("shared next steps are grouped without losing separate page anchors", () => {
  const directions = [8, 9].map(page_number => ({
    status: "open", source: { ...a, page_number, quote: "Plan on page " + page_number }, progress: [],
  }));
  const text = planMarkdown(make({ ...selection, directions }));
  assert.equal((text.match(/当前进展待查/g) ?? []).length, 1);
  assert.match(text, /当前进展待查。 \[3\] \[4\]/);
  assert.match(text, /Plan on page 8/);
  assert.match(text, /Plan on page 9/);
});
