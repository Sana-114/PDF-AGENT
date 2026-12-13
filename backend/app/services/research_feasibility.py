"""Compare a proposed experiment with local passages. No global novelty inference."""

import json
import re
import unicodedata

from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.future_work import FUTURE_TITLE, future_goal_quotes, is_future_plan
from app.models.document import Document
from app.schemas.agent import EvidenceAnchor
from app.schemas.comparison import (
    DisputeFinding,
    ExperimentPlan,
    FeasibilityReport,
    RelatedPaper,
    ResearchLead,
    TopicMatch,
)
from app.services.dispute_discovery import (
    LAYER,
    PROJECTIONS,
    RECURRENCE,
    SPLIT,
    body_chunks,
    discover_disputes,
    local_scan,
    same_work,
)
from app.services.evidence_review import EvidenceReviewService
from app.services.hypothesis import hypothesis_sources, preview_evidence

# Aliases collapse into a single concept. Match English token boundaries even
# inside mixed Chinese questions, e.g. "使用LoRA" should not also match QLoRA.
ALIASES = {
    "LayerNorm": (r"layer[ -]?norm(?:ali[sz]ation)?|pre-ln|post-ln", r"层归一化|层规范化"),
    "残差": (r"residuals?", r"残差"),
    "预热": (r"warm[ -]?up", r"预热"),
    "学习率": (r"learning rates?", r"学习率"),
    "投影": (r"projections?|w_?[qv]", r"投影"),
    "循环": (r"recurren(?:ce|t)|rnn", r"循环结构|循环计算|循环"),
    "注意力": (r"attention", r"注意力"),
    "量化": (r"quanti[sz](?:ation|ed|e)", r"量化"),
    "微调": (r"fine[ -]?tun(?:ing|ed|e)", r"微调"),
    "上下文": (r"context(?: window)?", r"上下文(?:窗口)?"),
    "准确率": (r"accuracy", r"准确率"),
    "困惑度": (r"perplexity", r"困惑度"),
    "延迟": (r"latency", r"延迟"),
    "显存": (r"gpu memory", r"显存"),
}
STOP = set(
    "the an and with or of on for in to is it by as at from this that we how what can does do "
    "compare using use under model models paper papers study effect impact "
    "improve performance".split()
)
WEAK = {"准确率", "困惑度", "延迟", "显存", "微调", "预热", "学习率", "投影"}
REPORT = re.compile(
    r"\bwe (?:show|find|train|use|propose|evaluate|observe|compare)|\bresults?\b|我们|实验表明",
    re.I,
)


def _pattern(english: str, chinese: str = "") -> re.Pattern:
    pattern = r"(?<![a-z0-9])(?:" + english + r")(?![a-z0-9])"
    return re.compile(pattern + ("|" + chinese if chinese else ""), re.I)


def _concepts(idea: str) -> dict[str, re.Pattern]:
    rest = unicodedata.normalize("NFKC", idea)
    terms = {}
    for label, aliases in ALIASES.items():
        pattern = _pattern(*aliases)
        if pattern.search(rest):
            terms[label] = pattern
            rest = pattern.sub(" ", rest)
    for word in re.findall(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", rest.casefold()):
        if len(word) > 1 and word not in STOP:
            terms[word] = _pattern(re.escape(word))
    # Allow free-form Chinese terms without decomposing them into single characters.
    rest = re.sub(
        r"序列建模|连接|适配|比较|能否|如何|是否|影响|使用|改变|提升|分析|研究|提高|降低|什么|模型|方法|效果|以及|[中的和对与在下]",
        " ",
        rest,
    )
    for word in re.findall(r"[\u3400-\u9fff]{2,}", rest):
        terms[word] = re.compile(re.escape(word))
    return dict(list(terms.items())[:16])


def _hits(terms: dict, text: str) -> list[str]:
    text = unicodedata.normalize("NFKC", text)
    return [term for term, pattern in terms.items() if pattern.search(text)]


def _relevant(terms: dict, hits: list[str]) -> bool:
    return bool(set(hits) - WEAK) if set(terms) - WEAK else bool(hits)


def _prior_work(db, doc, terms, number):
    best, rank = None, (0, False, False)
    for chunk, blocks, kind in body_chunks(db, doc):
        if FUTURE_TITLE.fullmatch((chunk.section or "").strip()):
            continue
        for sentence in SPLIT.split(chunk.text):
            quote = sentence.strip()
            if not 16 <= len(quote) <= 700 or is_future_plan(quote) or quote.endswith(("?", "？")):
                continue
            hits = _hits(terms, quote)
            score = len(hits), bool(REPORT.search(quote)), kind == "abstract"
            if score <= rank or not _relevant(terms, hits):
                continue
            rank = score
            best = TopicMatch(
                terms=hits,
                source=EvidenceAnchor(
                    evidence_id=f"P{number}",
                    chunk_id=chunk.id,
                    document_id=doc.id,
                    document_title=doc.title or doc.original_filename,
                    page_number=chunk.page_number,
                    section=chunk.section,
                    block_ids=blocks,
                    bbox=json.loads(chunk.bbox_json) if chunk.bbox_json else None,
                    quote=quote,
                    score=0,
                    retrieval_mode="local_context",
                    source_type=kind,
                ),
            )
    return best


def _relevant_contrasts(terms: dict, findings: list[DisputeFinding]) -> list[DisputeFinding]:
    contrasts = []
    for row in findings:
        topic = _hits(terms, row.topic)
        if not set(topic) - WEAK:
            continue
        # Only the subject and the explicitly manipulated variable qualify.
        # A fixed control ("quantization" in the projection protocol) is
        # neither the user's intervention nor evidence of a new experiment.
        covered = set(topic)
        if row.topic == LAYER:
            covered.add("预热")
        if set(terms) <= covered:
            contrasts.append(row)
    contrasts.sort(key=lambda row: -len(_hits(terms, row.topic)))
    return contrasts


def related_papers(db: Session, documents: list[Document], idea: str) -> list[RelatedPaper]:
    """Rank only indexed body matches. A title alone cannot qualify a paper."""
    terms = _concepts(idea)
    if not terms:
        return []
    ranked = []
    for i, doc in enumerate(documents, 1):
        match = _prior_work(db, doc, terms, i)
        if match:
            rank = (
                len(match.terms),
                len(_hits(terms, doc.title or "")),
                bool(REPORT.search(match.source.quote)),
            )
            ranked.append((rank, doc, match))
    # Prefer a newer arXiv version among matches for the same work, then
    # order the distinct works by the strength of the retained passages.
    chosen = []
    for row in sorted(ranked, key=lambda r: r[1].arxiv_version or 0, reverse=True):
        if not any(same_work(row[1], other[1]) for other in chosen):
            chosen.append(row)
    chosen.sort(key=lambda r: r[0], reverse=True)
    # Rank both sides together so a key comparator cannot fall outside the
    # six-document selection simply because it uses fewer query terms.
    paired = {}
    if len(chosen) >= 2 and set(terms) - WEAK:
        _, _, findings, _ = local_scan(
            db, [doc for _, doc, _ in chosen], relevant=lambda text: bool(_hits(terms, text))
        )
        for row in _relevant_contrasts(terms, findings):
            for side in row.sides:
                paired.setdefault(side.source.document_id, row.topic)

    by_id = {doc.id: match for _, doc, match in chosen}
    return [
        RelatedPaper(
            terms=by_id[key].terms, source=by_id[key].source, contrast_topic=paired.get(key)
        )
        for key in dict.fromkeys([*paired, *by_id])
    ]


# Proposed controls and metrics are authored protocols, never paper findings.
PROTOCOLS = {
    PROJECTIONS: ExperimentPlan(
        comparison="比较只适配 Q、V 与适配全部线性层，两组另与全量微调基线比较。",
        controls="固定基座、量化设置、训练集和步数。调整各层秩，让两组可训练参数总量接近并记录差值。",
        measurement="在同一测试集报告任务分数、与全量微调的差距和峰值显存。至少重复三次，列出均值和标准差。",
    ),
    LAYER: ExperimentPlan(
        comparison="分别训练 Pre-LN 和 Post-LN，每种结构各跑有预热与无预热两组。",
        controls="固定模型深度、初始化方法、峰值学习率、批大小和训练数据顺序。",
        measurement="按相同步数比较验证损失与梯度范数。每组至少三个随机种子，单列发散次数。",
    ),
    RECURRENCE: ExperimentPlan(
        comparison="在不同序列长度下比较循环状态更新与注意力缓存两种推理方式。",
        controls="尽量匹配模型参数量与验证困惑度，固定硬件、精度、批大小和生成长度。",
        measurement="分别记录首词延迟、逐词延迟和峰值显存，并报告困惑度差异。",
    ),
}


def _protocol(row: DisputeFinding) -> ExperimentPlan:
    if row.topic in PROTOCOLS:
        return PROTOCOLS[row.topic]
    return ExperimentPlan(
        comparison=f"针对「{row.topic}」，先复现两篇原文的各自设置，再逐项交换不同条件。",
        controls="统一数据划分、基线、计算预算与评价口径，每次只改一项。",
        measurement="按同一指标记录各组相对基线的变化。至少重复三次，核对差异方向是否稳定。",
    )


def _sources(db, docs, terms):
    matches = [m for i, doc in enumerate(docs, 1) if (m := _prior_work(db, doc, terms, i))]
    pool = EvidenceReviewService(db).prepare(docs)
    anchors = {a.evidence_id: a for a in pool.future_work_evidence + pool.evidence}
    leads = []
    selected = {doc.id for doc in docs}
    for direction in pool.directions:
        source = anchors[direction.source_evidence_id]
        goal = next(
            (
                q
                for q in future_goal_quotes(source.quote)
                if q in direction.text and _relevant(terms, _hits(terms, q))
            ),
            None,
        )
        if not goal or not source.block_ids:
            continue
        status = direction.status
        progress = [anchors[k] for k in direction.progress_evidence_ids if k in anchors]
        record = direction.confirmation or direction.assessment
        if record and status in {"confirmed_addressed", "evidence_addressed"}:
            progress = [a for a in record.progress_evidence if a.document_id in selected]
            # A saved verdict may rely on papers outside this comparison.
            # Do not disclose those passages or assert closure without them.
            if not progress or len(progress) != len(record.progress_evidence):
                status = "possibly_addressed"
        leads.append(
            ResearchLead(
                status=status,
                source=source.model_copy(update={"quote": goal}),
                progress=progress,
            )
        )
    related = {m.source.document_id for m in matches} | {lead.source.document_id for lead in leads}
    citations = [
        anchors[edge.evidence_id]
        for edge in pool.citation_relations
        if {edge.source_document_id, edge.target_document_id} <= related
    ]
    return matches, leads, citations


async def assess_idea(db: Session, documents: list[Document], idea: str) -> FeasibilityReport:
    terms = _concepts(idea)
    docs, skipped = [], []
    for doc in documents:
        if any(same_work(doc, existing) for existing in docs):
            skipped.append(doc.id)
        else:
            docs.append(doc)
    matches, leads, citations = await run_in_threadpool(_sources, db, docs, terms)
    scan = await discover_disputes(db, docs)
    contrasts = _relevant_contrasts(terms, scan.findings)
    # A partial match may warrant reading, but must not trigger a protocol
    # about an unrelated intervention just because a method name coincides.
    experiment = _protocol(contrasts[0]) if contrasts else None
    preview = preview_evidence(idea, documents, hypothesis_sources(contrasts, matches))
    return FeasibilityReport(
        preview=preview,
        terms=list(terms),
        matches=matches,
        directions=leads,
        contrasts=contrasts,
        citations=citations,
        experiment=experiment,
        skipped_versions=skipped,
        missing_text=[key for key, count in scan.scanned_chunks.items() if not count],
    )
