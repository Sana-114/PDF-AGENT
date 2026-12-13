"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import { assessIdea, EvidenceAnchor, FeasibilityReport } from "../lib/api";
import HypothesisCheck from "./HypothesisCheck";
import { readableRequestError } from "../lib/requestError";

interface Props {
  ids: string[];
  idea: string;
  setIdea: (value: string) => void;
  onOpenEvidence: (source: EvidenceAnchor) => void;
}

const progressLabel = {
  open: "原文计划，当前进展待核实",
  possibly_addressed: "需核对后续进展",
  confirmed_addressed: "已人工确认解决",
  evidence_addressed: "已有进展证据，已排除",
};

export default function ResearchFeasibility({ ids, idea, setIdea, onOpenEvidence }: Props) {
  const [result, setResult] = useState<FeasibilityReport | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const pending = useRef<AbortController | null>(null);

  useEffect(() => () => pending.current?.abort(), []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy || ids.length < 2 || idea.trim().length < 2) return;
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    setResult(null);
    setError("");
    try {
      const response = await assessIdea(ids, idea.trim(), controller.signal);
      if (!controller.signal.aborted) setResult(response);
    } catch (err) {
      if (!controller.signal.aborted) setError(readableRequestError(err, "选题分析失败"));
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  function excerpt(source: EvidenceAnchor, label: string) {
    return (
      <section key={source.evidence_id}>
        <small>{source.document_title}</small>
        <strong>{label}</strong>
        <blockquote>{source.quote}</blockquote>
        <button type="button" data-evidence-id={source.evidence_id} onClick={() => onOpenEvidence(source)}>
          {source.evidence_id} · 查看原文第 {source.page_number} 页
        </button>
      </section>
    );
  }

  const plan = result?.experiment;
  const missing = result?.terms.filter(term => !result.matches.some(m => m.terms.includes(term))) ?? [];
  const split = result && result.terms.length > 1 && !missing.length &&
    !result.matches.some(m => m.terms.length === result.terms.length);
  return (
    <section className="dispute-panel feasibility" aria-label="选题分析" aria-busy={busy}>
      <form onSubmit={submit}>
        <label htmlFor="research-idea">想研究什么？</label>
        <div>
          <input id="research-idea" value={idea} maxLength={400} disabled={busy}
            placeholder="输入方法名和实验条件，如 LoRA 投影、LayerNorm 预热"
            onChange={e => { setIdea(e.target.value); setResult(null); setError(""); }} />
          <button disabled={busy || ids.length < 2 || idea.trim().length < 2}>
            {busy ? "正在核对…" : "分析选题"}
          </button>
        </div>
      </form>
      <small>在所选论文中按关键词和常用中英术语查找。仅限本地文献，无法判定整个领域的创新性。</small>
      {ids.length < 2 && <p>请至少选择两篇已解析的论文。</p>}
      {error && <p role="alert">{error}</p>}
      {result && <>
        <div role="status">
          <p>检索词　{result.terms.join(" · ") || "没有提取到具体术语，请补充方法名"}</p>
          {missing.length > 0 && <p>展示的正文线索未覆盖「{missing.join("、")}」，建议另查这些条件。</p>}
          {split && <p>检索词分散在不同原句中，尚不能确认论文做过这组联合实验。</p>}
          {result.skipped_versions.length > 0 && <p>已跳过 {result.skipped_versions.length} 份疑似重复版本。</p>}
          {result.missing_text.length > 0 && <p>{result.missing_text.length} 篇缺少可检索正文。</p>}
          {!result.contrasts.length && (
            <p>{result.matches.length || result.directions.length
              ? "找到了相关原句，尚未匹配到可直接设计对照实验的差异。建议补充基线论文或缩小检索范围。"
              : "未找到相关原句。请尝试英文术语或补充论文，不能据此认定研究空白。"}</p>
          )}
        </div>
        {result.preview.evidence_ids.length > 0 && (
          <HypothesisCheck ids={ids} idea={idea.trim()} result={result}
            onOpenEvidence={onOpenEvidence} />
        )}
        {result.contrasts.map((contrast, i) => (
          <article key={contrast.sides[0].source.evidence_id}>
            <h3>{contrast.topic}</h3>
            <p>{contrast.explanation}</p>
            <div className="dispute-sides">
              {contrast.sides.map(side => excerpt(side.source, side.position))}
            </div>
            {i === 0 && plan && (
              <div className="experiment-plan">
                <h3>对照实验草案</h3>
                <small>以下是建议验证的方案，尚未运行。</small>
                <dl>
                  <dt>实验分组</dt><dd>{plan.comparison}</dd>
                  <dt>固定条件</dt><dd>{plan.controls}</dd>
                  <dt>记录指标</dt><dd>{plan.measurement}</dd>
                </dl>
              </div>
            )}
          </article>
        ))}
        {result.matches.length > 0 && <details open={!plan}>
          <summary>正文线索 · {result.matches.length} 篇</summary>
          <p>每篇列出一条相关原句。术语重合只能作为阅读线索。</p>
          <div className="dispute-sides">{result.matches.map(m => excerpt(m.source, m.terms.join(" · ")))}</div>
        </details>}
        {result.directions.length > 0 && <details>
          <summary>作者的后续计划 · {result.directions.length} 条</summary>
          {result.directions.map(d => (
            <div className="dispute-sides" key={d.source.evidence_id}>
              {excerpt(d.source, progressLabel[d.status])}
              {d.progress.map(source => excerpt(source, "后续文献线索"))}
            </div>
          ))}
        </details>}
        {result.citations.length > 0 && <details>
          <summary>相关论文之间的引用 · {result.citations.length} 条</summary>
          <div className="dispute-sides">
            {result.citations.map(source => excerpt(source, "参考文献条目"))}
          </div>
        </details>}
      </>}
    </section>
  );
}
