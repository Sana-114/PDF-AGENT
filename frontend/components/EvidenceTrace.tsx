import type { AgentTraceStep, EvidenceAnchor } from "../lib/api";
import { citedSources } from "../lib/evidenceTrace";

const titles: Record<string, string> = {
  search_evidence: "检索原文",
  review_measurements: "比较条件",
  audit_evidence_scope: "文献范围",
  expand_writing_context: "补充上下文",
  "llm.compare_documents": "跨文献对比",
  "llm.generate_grounded_answer": "生成与初检",
  "llm.audit_source_coverage": "来源覆盖",
  "llm.audit_numeric_completeness": "数值复核",
  "llm.review_relational_claims": "关系复核",
  "llm.review_comparison_source": "比较依据",
  audit_structured_field_support: "栏目依据",
  normalize_explicit_citations: "整理引用",
  calculate_table_comparison: "表格计算",
  audit_table_answer_consistency: "表格一致性",
  project_explicit_optimizer_fields: "优化器参数",
  quote_explicit_normalization_changes: "归一化位置",
  audit_answer_completeness: "回答完整性",
  audit_answerability: "可回答性",
};

const statuses: Record<string, string> = {
  ok: "完成", conflict: "条件不同", insufficient: "证据不足", incomplete: "未覆盖全部问题",
  degraded: "部分降级", fallback: "已切换方案", skipped: "跳过", failed: "失败", rejected: "有内容未通过",
};

interface Props {
  result: {
    trace: AgentTraceStep[];
    claims: { evidence_ids: string[] }[];
    evidence: EvidenceAnchor[];
  };
  onOpenEvidence: (source: EvidenceAnchor) => void;
}

export default function EvidenceTrace({ result, onOpenEvidence }: Props) {
  if (!result.trace.length) return null;
  const { linked, sources } = citedSources(result.claims, result.evidence);
  const papers = new Set(sources.map(s => s.document_id)).size;
  const count = result.claims.length;
  return (
    <details className="evidence-trace">
      <summary>
        查看核对过程
        <span>{sources.length ? `引用 ${papers} 篇文献 · ${sources.length} 处原文` : "暂无可定位引用"}</span>
      </summary>
      <ol>
        {result.trace.map((step, index) => (
          <li key={`${step.skill}-${index}`}>
            <div>
              <strong>{titles[step.skill] ?? "其他检查"}</strong>
              <span data-state={step.status}>{statuses[step.status] ?? step.status}</span>
              {step.duration_ms > 0 && <time>{step.duration_ms} ms</time>}
            </div>
            <p>{step.summary}</p>
          </li>
        ))}
        <li>
          <div><strong>引用定位</strong></div>
          <p>{count ? "引用可定位的陈述 " + linked + " / " + count + "。" : "本轮没有可核对的陈述。"}
            {sources.length > 0 && "点击页码，核对原文是否支持结论。"}</p>
          {sources.map(source => (
            <button key={source.evidence_id} type="button" title={source.document_title || source.quote}
              onClick={() => onOpenEvidence(source)}>
              {source.evidence_id} · 第 {source.page_number} 页
            </button>
          ))}
        </li>
      </ol>
    </details>
  );
}
