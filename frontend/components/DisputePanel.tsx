"use client";

import { useEffect, useRef, useState } from "react";
import { DisputeReport, EvidenceAnchor, scanDisputes } from "../lib/api";
import { readableRequestError } from "../lib/requestError";

const kinds = { direction: "结果方向相反，待核实", conditions: "比较条件有别", method: "方法选择不同" };

interface Props {
  ids: string[];
  onOpenEvidence: (source: EvidenceAnchor) => void;
  onExplore: (topic: string) => void;
  onFollowUp: (ids: string[], prompt: string) => void;
}

export default function DisputePanel({ ids, onOpenEvidence, onFollowUp, onExplore }: Props) {
  const [report, setReport] = useState<DisputeReport | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const pending = useRef<AbortController | null>(null);

  async function run(selected: string[], semantic: boolean) {
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    setError("");
    try {
      const result = await scanDisputes(selected, semantic, controller.signal);
      if (!controller.signal.aborted) setReport(result);
    } catch (err) {
      if (!controller.signal.aborted) setError(readableRequestError(err, "分歧查找失败"));
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  useEffect(() => {
    if (ids.length >= 2) void run(ids, false);
    return () => pending.current?.abort();
  }, [ids]);

  if (ids.length < 2) return <p>请至少选择两篇已解析的论文。</p>;
  const extra = report?.findings.filter(row => row.origin === "semantic").length ?? 0;
  return (
    <section className="dispute-panel" aria-label="分歧线索" aria-busy={busy}>
      <header>
        <strong>{report ? `${report.findings.length} 组线索` : "查找分歧"}</strong>
        {report && <span>已检查 {Object.values(report.scanned_chunks).reduce((a, b) => a + b, 0)} 个正文片段</span>}
        <button type="button" disabled={busy} onClick={() => run(ids, Boolean(report))}>
          {report ? "用模型补查" : "重新扫描"}
        </button>
      </header>
      <small>先在本地比对原文。模型补查会向已配置的服务发送每篇最多 6 条摘录，可能产生费用。</small>
      {error && <p role="alert">{error}</p>}
      <div role="status">
        {busy && <p>{report ? "正在比对摘录并逐条复核…" : "正在检查所选论文…"}</p>}
        {report?.semantic_status === "unavailable" && <p>模型补查未完成，以下仅显示本地结果。</p>}
        {report?.semantic_status === "insufficient" && <p>可供补查的不同论文摘录不足。</p>}
        {!busy && report?.semantic_status === "checked" && <p>模型补查展示 {extra} 组线索，另有 {report.filtered_count} 组未通过筛选。</p>}
        {report && report.skipped_pairs > 0 && <p>已跳过 {report.skipped_pairs} 组疑似同一作品的文献。</p>}
        {report && Object.values(report.scanned_chunks).includes(0) && <p>部分论文缺少可检索的正文。</p>}
        {report && !report.findings.length && <p>未找到双方都有原文依据的分歧。不能据此认定结论一致。</p>}
        {report?.truncated && <p>仅展示前 12 组，可减少选中的论文进一步查看。</p>}
      </div>
      {report?.findings.map(row => (
        <article key={row.sides[0].source.evidence_id}>
          <small>{kinds[row.kind]} · {row.origin === "local" ? "原文匹配" : "模型补查"}</small>
          <h3>{row.topic}</h3>
          {row.origin === "local" && <p>{row.explanation}</p>}
          <div className="dispute-sides">
            {row.sides.map(({ source, position }) => (
              <section key={source.evidence_id}>
                <small>{source.document_title}</small>
                <strong>{position}</strong>
                <blockquote>{source.quote}</blockquote>
                <button type="button" data-evidence-id={source.evidence_id}
                  onClick={() => onOpenEvidence(source)}>
                  {source.evidence_id} · 查看原文第 {source.page_number} 页
                </button>
              </section>
            ))}
          </div>
          <button type="button" onClick={() => onFollowUp(
            row.sides.map(side => side.source.document_id),
            `围绕“${row.topic}”，两篇论文各自采用了什么方法和评价条件？原文能否支持相反的结论？请分别给出依据。`,
          )}>带入这两篇继续提问</button>
          <button type="button" onClick={() => onExplore(row.topic)}>带入选题分析</button>
        </article>
      ))}
    </section>
  );
}
