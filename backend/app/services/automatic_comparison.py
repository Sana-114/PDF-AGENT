"""Answer focused two-paper measurement questions from cited records."""

import re
from decimal import Decimal
from time import perf_counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document import Document, DocumentStatus
from app.schemas.agent import AgentTraceStep, EvidenceAnchor
from app.schemas.comparison import (
    ComparisonAuditRead,
    ComparisonClaimRead,
    ComparisonPaperRead,
    ComparisonStatsRead,
    CrossPaperComparisonRead,
)
from app.services.answer_completeness import current_question
from app.services.metric_review import (
    Metric,
    Observation,
    ReviewRequest,
    comparison_conclusion,
    parameter_targets,
    review,
)
from app.services.paper_comparison import build_comparison_matrix
from app.services.retrieval import HybridRetriever


def comparison_metric(question: str) -> Metric | None:
    """Leave open-ended, multi-topic and calculation requests with the general agent."""
    if not re.search(
        r"比较|对比|大小|谁|哪个|哪篇|可比|能比|直接比|口径|比.+[大小多少高低]|"
        r"\b(compare|comparison|comparable|larger|smaller|versus|vs|more parameters)\b",
        question,
        re.I,
    ):
        return None
    if re.search(
        r"上下文|训练设置|架构|方法|机制|原因|为什么|差值|多少倍|相差|提升|分别介绍|性能|速度|"
        r"学习率|超参数|优化器|训练时长|训练成本|参数设置|训练参数和|token 数|令牌数|"
        r"训练数据|数据集规模|训练序列|模型结构|推理成本|训练时间|训练步骤|training data|"
        r"GPU|context|architecture|difference|improvement|why|how much|tokens?\s+(?:used|trained)",
        question,
        re.I,
    ):
        return None
    targets = parameter_targets(question)
    if len(targets) == 1 or len(targets) > 3:
        return None
    if re.search("BLEU", question, re.I):
        if (
            not targets
            and not re.search(r"参数|parameters?", question, re.I)
            and len(bleu_values(question)) == 2
        ):
            return "bleu"
        return None
    if not targets and re.search(
        r"激活|可训练|专家|基线|对照|消融|trainable|active|activated|expert|baseline|ablation",
        question,
        re.I,
    ):
        return None
    if re.search(
        r"参数量|模型参数|总参数|激活参数|参数规模|"
        r"parameter counts?|number of parameters|more parameters",
        question,
        re.I,
    ):
        return "parameters"
    if len(targets) >= 2 and not re.search(
        r"tokens?|词元|训练数据|样本量|字节|内存", question, re.I
    ):
        return "parameters"
    return None


def bleu_values(question):
    # Avoid years, version suffixes, or the digits in the paper titles.
    return [Decimal(n) for n in re.findall(r"(?<![a-zA-Z0-9_.-])\d{1,2}\.\d+(?![0-9.])", question)]


def matching_records(group: list[Observation], requested: set[str], metric: Metric):
    """Keep one anchor per measured value and condition, with explicit scopes first."""
    selected = {}
    for index, row in enumerate(group):
        # Explicit baseline sizes remain searchable by value, but cannot
        # stand in for the paper's main model in an unqualified comparison.
        if not requested and re.search(
            r"\b(?:baseline|ablation|control model)\b|基线模型|对照模型|消融实验", row.excerpt, re.I
        ):
            continue
        if requested and record_value(row, metric) not in requested:
            continue
        if (
            metric == "parameters"
            and not row.conditions
            and (not requested or any(group[i].value == row.value for i in selected.values()))
        ):
            continue
        key = (record_value(row, metric), tuple(sorted(row.conditions.items())))
        selected.setdefault(key, index)
    return list(selected.values())


def select_records(result, metric, question):
    requested = {"".join(target) for target in parameter_targets(question)}
    if metric == "bleu":
        requested = {format(n.normalize(), "f") for n in bleu_values(question)}
    choices = [matching_records(group, requested, metric) for group in result.groups]
    # A value may occur in both papers. Keep only assignments that satisfy
    # the complete pair of requested quantities, regardless of selection order.
    if len(requested) == 2:
        left, right = result.groups
        pairs = [
            (i, j)
            for i in choices[0]
            for j in choices[1]
            if record_value(left[i], metric) != record_value(right[j], metric)
        ]
        if len(pairs) == 1:
            choices = [[pairs[0][0]], [pairs[0][1]]]
        elif len(pairs) > 1:
            records = [
                [group[i] for i in indices]
                for group, indices in zip(result.groups, choices, strict=True)
            ]
            return records, [], "有多个可能的数值组合，请指定论文、任务与统计口径。"
    records = [
        [group[i] for i in indices] for group, indices in zip(result.groups, choices, strict=True)
    ]
    values = {record_value(row, metric) for group in records for row in group}
    if not all(records) or not requested.issubset(values):
        return records, [], "原文未能确认两篇论文中所问的全部数值，请补充数值或页码。"
    for group in records:
        scopes = [r.conditions.get("参数口径") for r in group]
        if len(group) > 1 and (len(group) != 2 or set(scopes) != {"总参数", "激活参数"}):
            return records, [], "找到了多组实验记录，请指定数值与统计口径后再比较。"
    pairs = [(i, j) for i in choices[0] for j in choices[1]]
    if not requested:
        pairs = [
            (i, j)
            for i, j in pairs
            if all(
                row.conditions.get("参数口径") == "总参数"
                for row in (result.groups[0][i], result.groups[1][j])
            )
        ]
        if not pairs:
            return records, [], "两篇论文的总参数量尚未同时确认，请指定要核对的参数口径。"
    return records, pairs, None


def record_value(row, metric):
    return format(Decimal(row.value).normalize(), "f") if metric == "bleu" else row.value


def collect_sources(document_ids, records, titles, result):
    evidence: list[EvidenceAnchor] = []
    papers = []
    for doc, group, candidates in zip(document_ids, records, result.groups, strict=True):
        anchors = {}
        for row in group:
            for source in [row.source, *row.condition_sources]:
                # Show the precise source sentence when it is a literal part
                # of the block. Composite table descriptions stay out of quotations.
                quote = source.quote
                if source is row.source and source.source_type != "table":
                    normalized = " ".join(quote.split())
                    if row.excerpt in normalized:
                        quote = row.excerpt
                key = (source.page_number, source.chunk_id, quote)
                if key not in anchors:
                    item = source.model_copy(
                        update={
                            "evidence_id": f"E{len(evidence) + 1}",
                            "document_title": titles[doc],
                            "quote": quote,
                        }
                    )
                    anchors[key] = item
                    evidence.append(item)
        papers.append(
            ComparisonPaperRead(
                document_id=doc,
                title=titles[doc],
                candidate_count=len(candidates),
                evidence_ids=[a.evidence_id for a in anchors.values()],
                evidence_count=len(anchors),
                evidence_page_count=len({a.page_number for a in anchors.values()}),
                source_types=list(dict.fromkeys(a.source_type for a in anchors.values())),
                coverage="supported" if anchors else "no_evidence",
            )
        )
    return papers, evidence


def render_comparison(papers, records, result, pairs, metric, label):
    lines = []
    for paper, group in zip(papers, records, strict=True):
        facts = []
        for row in group:
            scope = row.conditions.get("参数口径", label)
            facts.append(f"{scope} {row.value}（第 {row.source.page_number} 页）")
        lines.append(f"《{paper.title}》{'、'.join(facts)}。")
    statuses = set()
    equal = True
    for i, j in pairs:
        finding = result.verdicts[i][j]
        statuses.add(finding.status)
        a, b = result.groups[0][i], result.groups[1][j]
        if finding.status == "comparable":
            equal = equal and record_value(a, metric) == record_value(b, metric)
            lines.append(comparison_conclusion(metric, a, b))
        elif finding.status == "conflict":
            lines.append(f"{a.value} 与 {b.value} 的{finding.reason}，不能直接排名。")
        else:
            lines.append(f"{finding.reason}，暂不排名。")
    if len(pairs) == 1 and any(len(group) > 1 for group in records):
        lines.append("激活参数单独列出，不参与总参数量的比较。")
    relation = "agreement" if equal else "difference"
    if "conflict" in statuses:
        relation = "conflict"
    elif "insufficient" in statuses:
        relation = "unclassified"
    return "\n".join(lines), relation, "insufficient" in statuses


def automatic_comparison(
    db: Session,
    question: str,
    document_ids: list[str] | None,
    *,
    documents: list[Document] | None = None,
) -> CrossPaperComparisonRead | None:
    if not document_ids or len(document_ids) != 2:
        return None
    question = current_question(question)
    metric = comparison_metric(question)
    if not metric:
        return None
    docs = (
        documents
        if documents is not None
        else db.scalars(
            select(Document).where(
                Document.id.in_(document_ids), Document.status == DocumentStatus.READY
            )
        ).all()
    )
    titles = {doc.id: doc.title or doc.original_filename for doc in docs}
    if len(titles) != 2:
        return None
    request = ReviewRequest(document_ids=tuple(document_ids), metric=metric, question=question)
    trace: list[AgentTraceStep] = []
    result = review(request, titles, HybridRetriever(db), db, trace=trace)
    started = perf_counter()
    records, pairs, notice = select_records(result, metric, question)
    papers, evidence = collect_sources(document_ids, records, titles, result)
    label = "参数量" if metric == "parameters" else "BLEU"
    claims: list[ComparisonClaimRead] = []
    if notice:
        answer, insufficient = notice, True
    else:
        answer, relation, insufficient = render_comparison(
            papers, records, result, pairs, metric, label
        )
        claims.append(
            ComparisonClaimRead(
                text=answer,
                dimension=label,
                relation=relation,
                evidence_ids=[a.evidence_id for a in evidence],
                document_ids=document_ids,
            )
        )
    reasons = list(dict.fromkeys(result.verdicts[i][j].reason for i, j in pairs))
    status = "insufficient" if insufficient else "ok"
    if claims and claims[0].relation == "conflict":
        status = "conflict"
    trace.append(
        AgentTraceStep(
            skill="review_measurements",
            status=status,
            summary=f"核对{label}。"
            + (notice or "。".join(reasons) + "。")
            + f"保留 {len(evidence)} 条原文证据。",
            duration_ms=round((perf_counter() - started) * 1000),
        )
    )
    stats = {claims[0].relation + "_count": 1} if claims else {}
    return CrossPaperComparisonRead(
        question=question,
        answer=answer,
        provider="metric_review",
        papers=papers,
        claims=claims,
        evidence=evidence,
        insufficient_evidence=insufficient,
        trace=trace,
        matrix=build_comparison_matrix(claims, papers, {a.evidence_id: a for a in evidence}),
        stats=ComparisonStatsRead(
            supported_document_count=sum(bool(p.evidence_ids) for p in papers), **stats
        ),
        audit=ComparisonAuditRead(
            derived_claim_count=len(claims),
            cross_document_claim_count=len(claims),
            referenced_document_count=2 if claims else 0,
            published_claim_citation_coverage=float(bool(claims)),
            evidence_utilization=float(bool(claims)),
        ),
    )
