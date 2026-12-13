import type { DocumentRecord, EvidenceAnchor, FeasibilityReport, HypothesisReport } from "./api";

export interface ClaimState {
  claim: string;
  report: HypothesisReport | null;
  busy: boolean;
}

export type Protocol = NonNullable<FeasibilityReport["experiment"]> & {
  contribution: string;
  rejection: string;
};

export const protocolFields = [
  ["contribution", "拟增加的研究内容"],
  ["comparison", "实验分组与基线"],
  ["controls", "固定条件"],
  ["measurement", "评价指标"],
  ["rejection", "什么结果会推翻假设"],
] as const;

interface PlanLine {
  text: string;
  refs: number[];
}

interface PlanSource {
  anchor: EvidenceAnchor;
  label: string;
}

export interface Plan {
  title: string;
  sections: { title: string; lines: PlanLine[] }[];
  sources: PlanSource[];
}

const labels = {
  counterexample: "可能的反例",
  supports: "已有支持证据",
  different_conditions: "比较条件不同",
};

function addSourceLine(lines: PlanLine[], text: string, ref: number) {
  const existing = lines.find(line => line.text === text);
  if (!existing) lines.push({ text, refs: [ref] });
  else if (!existing.refs.includes(ref)) existing.refs.push(ref);
}

export function buildPlan(
  idea: string, ids: string[], library: DocumentRecord[], result: FeasibilityReport,
  check: ClaimState, protocol: Protocol,
): Plan | null {
  if (check.busy) return null;
  const selected = new Map(library.filter(d => ids.includes(d.id) && d.status === "ready" &&
    !result.skipped_versions.includes(d.id)).map(d => [d.id, d]));
  const sources: PlanSource[] = [];
  const sections: Plan["sections"] = [];
  function cite(source: EvidenceAnchor): number {
    const doc = selected.get(source.document_id);
    if (!doc || !source.quote.trim() || !Number.isInteger(source.page_number) || source.page_number < 1) return 0;
    const existing = sources.findIndex(({ anchor }) => anchor.document_id === source.document_id &&
      anchor.page_number === source.page_number && anchor.quote === source.quote);
    if (existing >= 0) return existing + 1;
    const label = [doc.title || source.document_title || doc.original_filename,
      doc.arxiv_id ? "arXiv " + doc.arxiv_id : "", "PDF 第 " + source.page_number + " 页",
    ].filter(Boolean).join(" · ");
    return sources.push({ anchor: source, label });
  }

  const background: PlanLine[] = [];
  for (const contrast of result.contrasts) {
    if (contrast.sides.length !== 2) return null;
    const refs = contrast.sides.map(side => cite(side.source));
    if (refs.includes(0)) return null;
    background.push({ text: contrast.topic + "。" + contrast.explanation, refs });
    for (const [i, side] of contrast.sides.entries()) {
      background.push({ text: side.position, refs: [refs[i]] });
    }
  }
  for (const match of result.matches) {
    const ref = cite(match.source);
    if (!ref) return null;
    if (!background.some(line => line.refs.includes(ref))) {
      addSourceLine(background, "相关正文提到「" + match.terms.join("、") + "」。", ref);
    }
  }
  if (!sources.length) return null;
  sections.push({ title: "文献依据", lines: background });

  const lines: PlanLine[] = [];
  const note = (text: string) => lines.push({ text, refs: [] });
  const claim = check.claim.trim();
  const report = check.report;
  if (claim) note("待验证的假设　" + claim);
  if (report?.status === "checked" && claim) {
    const anchors = new Map([
      ...result.contrasts.flatMap(row => row.sides.map(side => side.source)),
      ...result.matches.map(m => m.source),
    ].map(source => [source.evidence_id, source]));
    for (const finding of report.findings) {
      const anchor = anchors.get(finding.evidence_id);
      if (!anchor || !result.preview.evidence_ids.includes(finding.evidence_id)) return null;
      lines.push({ text: labels[finding.relation] + "　" + finding.reason, refs: [cite(anchor)] });
    }
    if (!report.findings.length) note("本次摘录不足以判断假设。");
    if (report.missing_scope.length) note("摘录中未找到完整名称　" + report.missing_scope.join("、"));
    if (report.scope_excluded || report.withheld) {
      note("本地条件筛选排除 " + report.scope_excluded + " 条，复核暂缓 " + report.withheld + " 条。");
    }
  } else {
    note(claim ? "假设尚无已完成的模型核查。" : "尚未提出研究假设。");
  }
  sections.push({ title: "研究假设与模型核查", lines });

  const followUp: PlanLine[] = [];
  for (const direction of result.directions) {
    // Closed topics must not reappear as proposed opportunities.
    if (direction.status !== "open" && direction.status !== "possibly_addressed") continue;
    const ref = cite(direction.source);
    if (!ref) return null;
    addSourceLine(followUp, direction.status === "open" ? "作者提出的计划，当前进展待查。" :
      "作者提出的计划可能已有后续进展，先核对是否已解决。", ref);
    for (const progress of direction.progress) {
      const next = cite(progress);
      if (next) addSourceLine(followUp, "后续文献线索，尚需核实。", next);
    }
  }
  if (followUp.length) sections.push({ title: "后续工作线索", lines: followUp });
  sections.push({ title: "拟开展的实验（尚未执行）", lines: protocolFields.map(([key, label]) => ({
    text: label + "　" + (protocol[key].trim() || "待补充"), refs: [],
  })) });
  const nextSteps: PlanLine[] = [];
  if (report?.status === "checked" && claim) {
    for (const item of report.findings) {
      const text = {
        counterexample: "优先复现反例，核对适用范围后再修订假设。",
        supports: "核对已有结果，说明拟增加的实验与原工作的区别。",
        different_conditions: "对齐任务、数据集和基线后再比较结果。",
      }[item.relation];
      if (!nextSteps.some(step => step.text === text)) nextSteps.push({ text, refs: [] });
    }
  }
  if (!nextSteps.length) nextSteps.push({ text: "补充直接报告目标任务和基线的论文，核对假设。", refs: [] });
  nextSteps.push({ text: "仅依据本次选中的文献与摘录，不能据此认定研究空白或首创性。", refs: [] });
  sections.push({ title: "下一步", lines: nextSteps });
  return { title: "研究计划 · " + idea, sections, sources };
}

// Keep user input, model output and PDF text literal in Markdown readers.
function literal(value: string) {
  return value.replace(/\s+/gu, " ").trim().replace(/&/g, "&amp;")
    .replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/([\\\x60*_[\]~|])/g, "\\$1");
}

export function planMarkdown(plan: Plan): string {
  const parts = ["# " + literal(plan.title)];
  for (const section of plan.sections) {
    parts.push("## " + section.title, ...section.lines.map(line =>
      "- " + literal(line.text) + line.refs.map(n => " [" + n + "]").join("")));
  }
  parts.push("## 原文出处");
  plan.sources.forEach(({ anchor, label }, index) => {
    parts.push("**[" + (index + 1) + "]** " + literal(label), "> " + literal(anchor.quote));
  });
  return parts.join("\n\n") + "\n";
}
