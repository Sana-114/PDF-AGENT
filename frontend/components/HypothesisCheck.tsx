"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import { checkHypothesis, EvidenceAnchor, FeasibilityReport } from "../lib/api";
import { readableRequestError } from "../lib/requestError";
import type { ClaimState } from "../lib/researchPlan";

interface Props {
  check: ClaimState;
  setCheck: (next: ClaimState) => void;
  ids: string[];
  idea: string;
  result: FeasibilityReport;
  onOpenEvidence: (source: EvidenceAnchor) => void;
}

const groups = [
  ["counterexample", "可能的反例", "先核对原文中的对象和条件，再决定是否缩小假设的适用范围。"],
  ["supports", "已有支持证据", "所选文献已提到这项结果。提出新贡献前，请说明新增的变量、数据或验证方式。"],
  ["different_conditions", "比较条件不同", "先统一评价指标、基线和任务，再比较结果。"],
] as const;

export default function HypothesisCheck({ ids, idea, result, onOpenEvidence, check, setCheck }: Props) {
  const { claim, report, busy } = check;
  const [error, setError] = useState("");
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => active.current?.abort(), []);

  const sources = new Map([
    ...result.contrasts.flatMap(row => row.sides.map(side => side.source)),
    ...result.matches.map(m => m.source),
  ].map(source => [source.evidence_id, source]));
  const { evidence_ids: keys, digest } = result.preview;
  const ready = keys.length > 0 && keys.every(key => sources.has(key));

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy || !ready || claim.trim().length < 5) return;
    const controller = new AbortController();
    active.current = controller;
    setCheck({ claim, report: null, busy: true });
    setError("");
    try {
      const response = await checkHypothesis(ids, idea, claim.trim(), digest, controller.signal);
      if (!controller.signal.aborted) setCheck({ claim, report: response, busy: false });
    } catch (err) {
      if (!controller.signal.aborted) {
        setError(readableRequestError(err, "假设核查未完成"));
        setCheck({ claim, report: null, busy: false });
      }
    }
  }

  function passage(key: string, reason?: string) {
    const source = sources.get(key);
    if (!source) return null;
    return (
      <section key={key}>
        {reason && <p>{reason}</p>}
        <small>{source.document_title}</small>
        <blockquote>{source.quote}</blockquote>
        <button type="button" onClick={() => onOpenEvidence(source)}>
          {key} · 查看原文第 {source.page_number} 页
        </button>
      </section>
    );
  }

  return (
    <details className="hypothesis-check">
      <summary>核查研究假设 · 寻找反例与已有成果</summary>
      <form onSubmit={submit} aria-busy={busy}>
        <label htmlFor="research-claim">用一句话写出可以被验证或推翻的判断</label>
        <textarea id="research-claim" rows={2} maxLength={400} value={claim} disabled={busy}
          placeholder="写清研究对象、实验条件和预期结果"
          onChange={event => { setCheck({ claim: event.target.value, report: null, busy: false }); setError(""); }} />
        <small>核查只使用本次选题的摘录。更换研究主题时，请先重新分析选题。</small>
        <details>
          <summary>查看将发送的 {keys.length} 条原句</summary>
          <div className="dispute-sides">{keys.map(key => passage(key))}</div>
        </details>
        <div>
          <small>点击后会把假设和上列原句发送给已配置的模型，最多两次请求，可能产生费用。</small>
          <button disabled={busy || !ready || claim.trim().length < 5}>
            {busy ? "正在核查…" : "用模型核查"}
          </button>
        </div>
      </form>
      {error && <p role="alert">{error}</p>}
      <div role="status">
        {report?.status === "unavailable" && <p>模型核查或复核未完成。未发布判断，仍可回看原文。</p>}
        {report?.status === "insufficient" && <p>没有可供核查的原句。</p>}
        {report?.status === "checked" && <>
          {!report.findings.length && <p>这些摘录不足以判断假设。建议补充直接报告实验结果的论文。</p>}
          {report.missing_scope.length > 0 && (
            <p>这些原句中未找到「{report.missing_scope.join("、")}」的完整名称，建议加入检索词后再分析。</p>
          )}
          {report.scope_excluded > 0 && <p>{report.scope_excluded} 条原句未写明假设中列出的全部限定条件，已排除。</p>}
          {report.withheld > 0 && <p>{report.withheld} 条候选判断未通过复核，已隐藏。</p>}
          <small>这是对所列原句的模型判断。未发现反例无法证明假设成立，也无法证明首次提出。</small>
        </>}
      </div>
      {groups.map(([kind, title, note]) => {
        const rows = report?.findings.filter(item => item.relation === kind);
        if (!rows?.length) return null;
        return (
          <section key={kind} aria-label={title}>
            <h3>{title}</h3>
            <p>{note}</p>
            <div className="dispute-sides">{rows.map(row => passage(row.evidence_id, row.reason))}</div>
          </section>
        );
      })}
    </details>
  );
}
