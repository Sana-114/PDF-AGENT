"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import { assessIdea, DocumentRecord, EvidenceAnchor, FeasibilityReport, findRelatedPapers, RelatedPaper } from "../lib/api";
import ResearchPlan from "./ResearchPlan";
import type { ClaimState } from "../lib/researchPlan";
import HypothesisCheck from "./HypothesisCheck";
import { readableRequestError } from "../lib/requestError";

interface Props {
  ids: string[];
  library: DocumentRecord[];
  onSelect: (ids: string[]) => void;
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

export default function ResearchFeasibility({ ids, library, onSelect, idea, setIdea, onOpenEvidence }: Props) {
  const [result, setResult] = useState<FeasibilityReport | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<"search" | "analysis" | null>(null);
  const [related, setRelated] = useState<RelatedPaper[] | null>(null);
  const [picks, setPicks] = useState<string[]>([]);
  const [check, setCheck] = useState<ClaimState>({ claim: "", report: null, busy: false });
  const collection = library.slice(0, 100);
  const stalePick = picks.some(id => !collection.some(doc => doc.id === id));
  const pending = useRef<AbortController | null>(null);

  useEffect(() => () => pending.current?.abort(), []);

  function reset() {
    setRelated(null);
    setResult(null);
    setError("");
    setCheck({ claim: "", report: null, busy: false });
  }

  async function submit(event: FormEvent, search = false) {
    event.preventDefault();
    if (busy || check.busy || idea.trim().length < 2) return;
    if (search ? collection.length < 2 : ids.length < 2 || related?.length) return;
    const controller = new AbortController();
    pending.current = controller;
    setBusy(search ? "search" : "analysis");
    reset();
    try {
      if (search) {
        const rows = await findRelatedPapers(collection.map(d => d.id), idea.trim(), controller.signal);
        if (!controller.signal.aborted) {
          setRelated(rows);
          const pairs = rows.filter(row => row.contrast_topic);
          setPicks((pairs.length >= 2 ? pairs : rows).slice(0, 6).map(m => m.source.document_id));
        }
      } else {
        const response = await assessIdea(ids, idea.trim(), controller.signal);
        if (!controller.signal.aborted) setResult(response);
      }
    } catch (err) {
      if (!controller.signal.aborted) setError(readableRequestError(err, "选题分析失败"));
    } finally {
      if (!controller.signal.aborted) setBusy(null);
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
    <section className="dispute-panel feasibility" aria-label="选题分析" aria-busy={!!busy || check.busy}>
      <form onSubmit={submit} className="idea-query">
        <label htmlFor="research-idea">想研究什么？</label>
        <div>
          <input id="research-idea" value={idea} maxLength={400} disabled={!!busy || check.busy}
            placeholder="输入方法名和实验条件，如 LoRA 投影、LayerNorm 预热"
            onChange={e => { setIdea(e.target.value); reset(); }} />
          <button type="button" className="lookup" onClick={e => submit(e, true)}
            disabled={!!busy || check.busy || collection.length < 2 || idea.trim().length < 2}>
            {busy === "search" ? "正在查找…" : "查找库内论文"}
          </button>
          <button disabled={!!busy || check.busy || ids.length < 2 || idea.trim().length < 2 || !!related?.length}>
            {busy === "analysis" ? "正在核对…" : "分析选题"}
          </button>
        </div>
      </form>
      <small>可先从{library.length > 100 ? "前 " : ""}{collection.length} 篇已解析论文中查找原句，或直接分析已选的 {ids.length} 篇。两步均在本地完成。</small>
      {related && <section className="related-papers" aria-label="库内论文候选">
        {!related.length ? <p>未找到正文匹配。请换用方法名或英文术语，也可以直接分析已选文献。</p> : <>
          <header>
            <strong>正文匹配 {related.length} 篇</strong>
            <span>{related.length === 1 ? "选用后请再勾选一篇对比文献" : "选 2 至 6 篇替换当前选择"}</span>
            <button type="button" onClick={() => setRelated(null)}>取消</button>
          </header>
          <div className="related-list">{related.map(({ source, terms, contrast_topic }) => {
            const id = source.document_id;
            const selected = picks.includes(id);
            return <section key={id}>
              <label>
                <input type="checkbox" checked={selected} disabled={!selected && picks.length >= 6}
                  onChange={() => setPicks(selected ? picks.filter(x => x !== id) : [...picks, id])} />
                {source.document_title}
              </label>
              <small>{terms.join(" · ")}{contrast_topic && "　可对照 · " + contrast_topic}</small>
              <blockquote>{source.quote}</blockquote>
              <button type="button" onClick={() => onOpenEvidence(source)}>查看原文第 {source.page_number} 页</button>
            </section>;
          })}</div>
          {stalePick && <p>文献库已变化，请重新查找。</p>}
          <button type="button" disabled={stalePick || picks.length < Math.min(2, related.length)} onClick={() => {
            onSelect(picks);
            setRelated(null);
          }}>选用这 {picks.length} 篇</button>
        </>}
      </section>}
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
          <HypothesisCheck check={check} setCheck={setCheck} ids={ids} idea={idea.trim()} result={result}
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
        <ResearchPlan idea={idea.trim()} ids={ids} result={result} check={check}
          library={library} onOpenEvidence={onOpenEvidence} />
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
