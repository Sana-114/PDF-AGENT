"use client";

import { useState } from "react";
import type { DocumentRecord, EvidenceAnchor, FeasibilityReport } from "../lib/api";
import { buildPlan, planMarkdown, protocolFields } from "../lib/researchPlan";
import type { ClaimState, Protocol } from "../lib/researchPlan";

interface Props {
  idea: string;
  ids: string[];
  library: DocumentRecord[];
  result: FeasibilityReport;
  check: ClaimState;
  onOpenEvidence: (source: EvidenceAnchor) => void;
}

export default function ResearchPlan({ idea, ids, library, result, check, onOpenEvidence }: Props) {
  const [protocol, setProtocol] = useState<Protocol>(() => ({
    contribution: "", comparison: "", controls: "", measurement: "", rejection: "",
    ...result.experiment,
  }));
  if (!result.contrasts.length && !result.matches.length) return null;
  const plan = buildPlan(idea, ids, library, result, check, protocol);
  if (!plan) return <p role="status">{check.busy ? "核查结束后可整理研究计划。" :
    "有引用无法对应当前文献，请重新分析选题。"}</p>;

  function download() {
    if (!plan) return;
    const file = new Blob([planMarkdown(plan)], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(file);
    const link = document.createElement("a");
    link.href = url;
    link.download = "PaperPilot-" + idea.replace(/[^\p{L}\p{N} -]/gu, "").slice(0, 48) + ".md";
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    <details className="research-plan">
      <summary>整理研究计划 · {plan.sources.length} 条原文出处</summary>
      <p>可修改实验草案，或补充自己的设计。假设与核查结果沿用上方内容。只在当前页面保留编辑，请在切换论文或选题前下载。</p>
      <div className="protocol-fields">
        {protocolFields.map(([key, label]) => (
          <label key={key}>{label}
            <textarea rows={2} value={protocol[key]} maxLength={1200} placeholder="待补充"
              onChange={e => setProtocol({ ...protocol, [key]: e.target.value })} />
          </label>
        ))}
      </div>
      <header>
        <strong>计划预览</strong>
        <button type="button" onClick={download}>下载 Markdown 计划</button>
      </header>
      <section aria-label="研究计划预览" className="plan-preview">
        <h3>{plan.title}</h3>
        {plan.sections.map(section => (
          <section key={section.title}>
            <h4>{section.title}</h4>
            {section.lines.map((line, index) => (
              <p key={index}>{line.text} {line.refs.map(ref => (
                <button key={ref} type="button" title={plan.sources[ref - 1].label}
                  aria-label={"查看出处 " + ref} onClick={() => onOpenEvidence(plan.sources[ref - 1].anchor)}>
                  [{ref}]
                </button>
              ))}</p>
            ))}
          </section>
        ))}
        <h4>原文出处</h4>
        {plan.sources.map(({ anchor, label }, i) => (
          <section key={i} className="plan-source">
            <button type="button" onClick={() => onOpenEvidence(anchor)}>[{i + 1}] {label}</button>
            <blockquote>{anchor.quote}</blockquote>
          </section>
        ))}
      </section>
    </details>
  );
}
