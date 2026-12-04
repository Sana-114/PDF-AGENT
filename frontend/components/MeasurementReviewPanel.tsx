"use client";

import { useState } from "react";
import { EvidenceAnchor, MeasurementReview, reviewMeasurements } from "../lib/api";
import { readableRequestError } from "../lib/requestError";

export default function MeasurementReviewPanel({ids, titles, question, onOpenEvidence}: {
  ids: string[]; titles: string[]; question: string; onOpenEvidence: (s: EvidenceAnchor) => void;
}) {
  const [metric, setMetric] = useState<"parameters" | "bleu">("bleu");
  const [data, setData] = useState<MeasurementReview | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [choices, setChoices] = useState([-1,-1]);
  const [copyNotice, setCopyNotice] = useState("");
  async function run() {
    setBusy(true);
    setData(null);
    setError("");
    setCopyNotice("");
    try {
      const result = await reviewMeasurements(metric, ids, question);
      setChoices(result.groups.map(group => group.length === 1 ? 0 : -1));
      setData(result);
    } catch (err) {
      setError(readableRequestError(err, "核对请求失败"));
    } finally { setBusy(false); }
  }
  const finding = data?.verdicts[choices[0]]?.[choices[1]];
  return <details className="metric-review">
    <summary>核对比较条件</summary>
    <label>指标 <select disabled={busy} value={metric} onChange={event => {
      setMetric(event.target.value === "bleu" ? "bleu" : "parameters"); setData(null); setError(""); setCopyNotice("");
    }}><option value="bleu">BLEU</option><option value="parameters">模型参数量</option></select></label>
    <button type="button" disabled={busy || ids.length !== 2} onClick={run}>
      {busy ? "正在查找原文…" : "查找实验记录"}
    </button>
    {ids.length !== 2 && <p>请选择两篇论文。</p>}
    {error && <p role="alert">{error}</p>}
    {data && <div className="metric-records">{data.groups.map((group, i) => {
      const row = group[choices[i]];
      return <section key={ids[i]}><strong>{titles[i]}</strong>
        {group.length ? <label>原文记录 <select value={choices[i]} onChange={event => {
          const next = [...choices]; next[i] = Number(event.target.value); setChoices(next); setCopyNotice("");
        }}>
          <option value={-1}>选择要核对的数值</option>
          {group.map((r, j) => <option key={j} value={j}>{r.value} · p.{r.source.page_number} · {r.excerpt.slice(0,90)}</option>)}
        </select></label> : <p>已补查该论文，仍缺少可定位的指标数值。暂缓比较。</p>}
        {row && <><blockquote>{row.excerpt}</blockquote>
          <p>{Object.entries(row.conditions).map(([k,v]) => k + "：" + v).join(" · ") || "原文未明确指标条件"}</p>
          <button type="button" onClick={() => onOpenEvidence(row.source)}>查看原文 · p.{row.source.page_number}</button>
          {row.condition_sources.map((s, n) => <button type="button" key={n} onClick={() => onOpenEvidence(s)}>评分条件 · p.{s.page_number}</button>)}</>}
      </section>;
    })}</div>}
    {finding && <article aria-live="polite"><strong>{{comparable:"可按该指标比较",conflict:"条件冲突",insufficient:"信息不足"}[finding.status]}</strong>
      <p>{finding.reason}</p><p>{finding.wording}</p>
      <button type="button" onClick={async () => {
        try {
          await navigator.clipboard.writeText(finding.wording);
          setCopyNotice("已复制");
        } catch {
          setCopyNotice("请选中上方文字复制");
        }
      }}>复制带页码的表述</button> <small role="status">{copyNotice}</small></article>}
  </details>;
}
