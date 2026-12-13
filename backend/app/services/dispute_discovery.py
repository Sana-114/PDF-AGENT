"""Local, question-independent screening of attributable cross-paper contrasts."""

import heapq
import json
import re
import unicodedata
from collections import defaultdict
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from itertools import combinations, product

from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.llm import get_llm_provider
from app.llm.base import GeneratedClaim, LLMConfigurationError, LLMResponseError
from app.llm.claim_review import validate_verdicts
from app.models.chunk import DocumentChunk
from app.models.document import Document
from app.schemas.agent import EvidenceAnchor
from app.schemas.comparison import DisputeFinding, DisputeReport, DisputeSide
from app.services.text_features import infer_source_type

# Do not turn a negative result, an omitted method or different setups into
# contradictions. Only explicit, independently matched assertions can be paired.
PRIORITY = {"direction": 0, "conditions": 1, "method": 2}
SPLIT = re.compile(r"(?<=[。！？])|(?<=[.!?])\s+(?=[A-Z\u3400-\u9fff])|\n+")
HEDGE = re.compile(
    r"\b(?:if|whether|might|could|may|would|hypothesi[sz]e|assume|unclear|perhaps)\b"
    r"|[?？]|可能|假设|是否|尚不清楚|未必|据称|并非|不一定",
    re.I,
)
ENTITY = r"[A-Za-z0-9][\w+/-]*(?: [\w+/-]+){0,3}"
EFFECT = re.compile(
    rf"(?:we (?:find|show|observe) that )?(?P<subject>{ENTITY}?) "
    r"(?P<verb>improves?|increases?|reduces?|decreases?|hurts?|does not improve) "
    r"(?P<metric>accuracy|performance|recall|precision|perplexity|latency|BLEU|F1|loss)"
    r"(?: (?:on|for|with|under) (?P<scope>[^.,;:!?]{1,80}))?[.!]?",
    re.I,
)
ZH_EFFECT = re.compile(
    r"(?P<subject>[\w+/-]{2,32}?)(?:在(?P<scope>[\w+/-]{1,32})上)?"
    r"(?P<verb>提高|提升|增加|降低|下降|未能提高|未能提升)了?"
    r"(?P<metric>准确率|性能|召回率|精度|困惑度|延迟|BLEU|F1|损失)[。！]?"
)
RANKING = re.compile(
    rf"(?P<a>{ENTITY}) outperforms (?P<b>{ENTITY}?) on (?P<scope>[^.,;:!?]{{1,80}})[.!]?",
    re.I,
)
GENERIC = re.compile(
    r"\b(?:our|we|it|they|this|that|these|those|baseline|model|method|approach|not|never|"
    r"no|without|only|also|generally|significantly|sometimes|did|does|can)\b|"
    r"本方法|该方法|我们|模型$|不|未|没有|仅|无法|不能|并没|并无|显著|并未|在",
    re.I,
)


@dataclass(frozen=True)
class Signal:
    topic: str
    position: str
    scope: str = ""


def _effects(text: str) -> Iterator[Signal]:
    match = EFFECT.fullmatch(text) or ZH_EFFECT.fullmatch(text)
    if match and not GENERIC.search(match["subject"]):
        verb = match["verb"].lower()
        # A qualitative improvement in loss or latency cannot be interpreted
        # as a numeric increase. Only keep explicit directions for these metrics.
        if match["metric"].lower() in {"loss", "latency", "perplexity"} and verb.startswith(
            ("improve", "hurt", "does not")
        ):
            return
        position = "上升"
        if verb.startswith(("reduce", "decrease", "hurt", "降低", "下降")):
            position = "下降"
        elif verb.startswith(("does not", "未能")):
            position = "未见提升"
        yield Signal(f"{match['subject']} · {match['metric']}", position, match["scope"] or "")
    ranking = RANKING.fullmatch(text)
    if ranking:
        a, b = ranking["a"], ranking["b"]
        if not GENERIC.search(f"{a} {b}") and a.casefold() != b.casefold():
            topic = " / ".join(sorted((a, b), key=str.casefold))
            yield Signal(topic, f"{a} 表现更好", ranking["scope"])


# Each side must independently state its choice. These are method/criterion
# distinctions, never an inferred claim that one paper disproved the other.
LAYER = "LayerNorm 与残差连接"
RECURRENCE = "序列建模中的循环结构"
PROJECTIONS = "LoRA 的 Q、V 投影适配"
DESIGN = {
    LAYER: (
        "method",
        "一处在残差相加后归一化，另一处把归一化放进残差分支。比较训练稳定性时还需核对学习率和预热设置。",
    ),
    RECURRENCE: (
        "method",
        "一处明确去掉循环结构，另一处保留循环计算形式。训练能否并行与推理时如何保存状态应分开比较。",
    ),
    PROJECTIONS: (
        "conditions",
        "在候选投影组合中表现最好，与能否达到全量微调水平，是两个不同的评价标准。还需核对基座模型和参数预算。",
    ),
}
QV = re.compile(r"\b(?:w_?q and w_?v|query and value(?: attention)? (?:projections?|matrices))\b")


def _designs(text: str) -> Iterator[Signal]:
    lower = text.casefold()
    if QV.search(lower) and not re.search(r"\b(?:did not|does not|never|neither) adapt", lower):
        if re.search(
            r"\b(?:cannot|not able to|fail to|unable to) (?:match|replicate|reach) "
            r"full fine[- ]?tuning performance",
            lower,
        ):
            yield Signal(PROJECTIONS, "未达到全量微调表现")
        elif "not" not in lower and re.search(
            r"adapting (?:both )?w_?q and w_?v (?:gives|yields|achieves) the best "
            r"(?:performance|result)",
            lower,
        ):
            yield Signal(PROJECTIONS, "在所测组合中表现最佳")
    if re.search(r"\b(?:not|never|no|cannot|failed|unable)\b|未使用|并不|没有|未采用", lower):
        return
    if re.search(
        r"residual connection.{0,80}followed by layer normali[sz]ation"
        r"|残差(?:相加|连接)后(?:进行|使用|采用)?层归一化",
        lower,
    ):
        yield Signal(LAYER, "残差相加后归一化")
    if re.search(
        r"pre[- ]ln.{0,60}(?:puts|places|applies) (?:the )?layer normali[sz]ation "
        r"inside the residual|在残差分支内(?:进行|使用|采用)层归一化",
        lower,
    ):
        yield Signal(LAYER, "残差分支内归一化")
    if re.search(r"\b(?:dispens\w* with|eschew\w*|eliminat\w*) recurrence\b|去除循环结构", lower):
        yield Signal(RECURRENCE, "去掉循环结构")
    if re.search(
        r"\b(?:formulate|express|represent) (?:the |our )?model as "
        r"(?:either a transformer or )?an rnn\b|可表示为循环神经网络",
        lower,
    ):
        yield Signal(RECURRENCE, "可表示为循环网络")


def _signals(quote: str) -> Iterator[Signal]:
    # Normalize only for matching. Return the actual sentence from the stored chunk.
    text = unicodedata.normalize("NFKC", " ".join(quote.split()))
    text = re.sub(r"(?<=[a-z])-\s+(?=[a-z])", "", text)
    if HEDGE.search(text):
        return
    yield from _effects(text)
    yield from _designs(text)


def _classify(left: Signal, right: Signal) -> tuple[str, str] | None:
    if left.position.casefold() == right.position.casefold():
        return None
    if left.topic in DESIGN:
        return DESIGN[left.topic]
    if "未见提升" in (left.position, right.position) and "下降" in (left.position, right.position):
        return None
    if left.scope.casefold() != right.scope.casefold():
        return "conditions", (
            f"两处限定条件分别为「{left.scope or '未说明'}」和「{right.scope or '未说明'}」。"
            "请先确认任务、数据集与基线是否可比。"
        )
    if "未见提升" in (left.position, right.position):
        return "conditions", "一处报告提升，另一处未发现提升。请核对实验设置和统计显著性。"
    scope = f"两处均提到「{left.scope}」。" if left.scope else "两句未注明完整实验条件。"
    return "direction", scope + "原文报告的方向相反，请复核指标定义、模型版本与实验设置。"


RESULT = re.compile(
    r"\b(?:we (?:show|find|demonstrate|observe|propose|introduce)|outperforms?|"
    r"contrary|in contrast|by contrast|unlike|instead|achieves?)\b|"
    r"我们(?:发现|提出|证明)|显著|相比|然而",
    re.I,
)


def body_chunks(db: Session, doc: Document) -> Iterator[tuple[DocumentChunk, list[str], str]]:
    rows = (
        select(DocumentChunk)
        .where(DocumentChunk.document_id == doc.id)
        .order_by(DocumentChunk.chunk_index)
    )
    for chunk in db.scalars(rows.execution_options(yield_per=64)):
        blocks = json.loads(chunk.block_ids_json)
        source_type = infer_source_type(chunk.section, blocks)
        if source_type not in {"text", "abstract"} or re.match(
            r"^(?:[\d.]+\s*)?(?:references|bibliography|参考文献|脚注)\b", chunk.section or "", re.I
        ):
            continue
        yield chunk, blocks, source_type


def _collect(
    db: Session, doc: Document, semantic: bool, relevant: Callable[[str], bool] | None = None
):
    groups = defaultdict(dict)
    highlights = []
    scanned = 0
    for chunk, blocks, source_type in body_chunks(db, doc):
        scanned += 1
        sentences = SPLIT.split(chunk.text)
        for index, sentence in enumerate(sentences):
            quote = sentence.strip()
            if not 6 <= len(quote) <= 700:
                continue
            if relevant and not relevant(quote):
                continue
            matches = list(_signals(quote))
            # Keep the highest-scoring sentences per paper, without loading
            # hundreds of pages or sending a list of filenames to a provider.
            rank = 0
            if semantic and 40 <= len(quote) <= 520 and not quote.endswith(("?", "？")):
                rank = 2 * bool(RESULT.search(quote))
                if re.search(
                    r"\b(?:without|rather than|instead of|whereas|is designed to|"
                    r"we (?:apply|use|train|replace|remove))\b|无需|不再|取代",
                    quote,
                    re.I,
                ):
                    rank += 3
                rank += 2 * bool(
                    re.search(r"conclu|discussion|结论|讨论", chunk.section or "", re.I)
                )
                rank += 3 if source_type == "abstract" else int(chunk.page_number == 1)
            if not matches and not rank:
                continue
            source = EvidenceAnchor(
                evidence_id=f"{chunk.id}-{index}",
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
                source_type=source_type,
            )
            if rank:
                heapq.heappush(highlights, (rank, -chunk.chunk_index, -index, source))
                if len(highlights) > 6:
                    heapq.heappop(highlights)
            for signal in matches:
                local = source
                if signal.topic == PROJECTIONS and "lora" not in quote.casefold():
                    # Wq and Wv alone do not identify the adaptation technique.
                    if not index or "lora" not in sentences[index - 1].casefold():
                        continue
                    start = chunk.text.find(sentences[index - 1])
                    end = chunk.text.find(quote, start + len(sentences[index - 1]))
                    if start < 0 or end < 0 or end + len(quote) - start > 700:
                        continue
                    local = source.model_copy(
                        update={"quote": chunk.text[start : end + len(quote)]}
                    )
                group = groups[signal.topic.casefold()]
                if signal not in group and len(group) < 8:
                    group[signal] = local
    return scanned, groups, [item[-1] for item in sorted(highlights, reverse=True)]


def same_work(a: Document, b: Document) -> bool:
    if a.duplicate_of_id == b.id or b.duplicate_of_id == a.id:
        return True
    if a.duplicate_of_id and a.duplicate_of_id == b.duplicate_of_id:
        return True
    if a.arxiv_id and b.arxiv_id:
        return re.sub(r"v\d+$", "", a.arxiv_id) == re.sub(r"v\d+$", "", b.arxiv_id)
    return bool(a.title and b.title and a.title.strip().casefold() == b.title.strip().casefold())


async def _semantic_pairs(documents, excerpts, existing):
    # Alias paper IDs so the provider receives only the selected sentences.
    papers = {doc.id: doc for doc in documents}
    labels = {doc.id: f"P{i}" for i, doc in enumerate(documents, 1)}
    sources = {f"E{i}": source for i, source in enumerate(excerpts, 1)}
    if len({s.document_id for s in excerpts}) < 2:
        return "insufficient", [], 0
    rows = [
        {"id": key, "paper": labels[source.document_id], "text": source.quote}
        for key, source in sources.items()
    ]
    try:
        provider = get_llm_provider()
        if not callable(getattr(provider, "propose_disputes", None)):
            return "unavailable", [], 0
        proposals = await provider.propose_disputes(
            {
                "covered_topics": sorted({item.topic for item in existing if item.topic in DESIGN}),
                "passages": rows,
            }
        )
        checks, candidates, audit_sources = [], [], {}
        seen = set()
        for proposal in proposals:
            sides = (proposal.left, proposal.right)
            ids = [side.id for side in sides]
            if any(
                side.id not in sources or side.excerpt not in sources[side.id].quote
                for side in sides
            ):
                continue
            left, right = (sources[key] for key in ids)
            if left.document_id == right.document_id or same_work(
                papers[left.document_id], papers[right.document_id]
            ):
                continue
            if left.quote == right.quote or frozenset(ids) in seen:
                continue
            seen.add(frozenset(ids))
            # Review each attribution against its own full sentence before
            # reviewing the comparison. Quoting only part could omit a negation.
            for side in sides:
                source = sources[side.id]
                audit_sources[side.id] = EvidenceAnchor(
                    evidence_id=side.id,
                    document_id=labels[source.document_id],
                    page_number=source.page_number,
                    quote=source.quote,
                    score=0,
                    retrieval_mode="local_context",
                )
                checks.append(
                    GeneratedClaim(
                        text=f"{proposal.topic}：{side.position}", evidence_ids=[side.id]
                    )
                )
            label = {
                "direction": "同条件下结果方向相反",
                "method": "方法不同",
                "conditions": "评价条件或目标不同",
            }[proposal.kind]
            # Compose the comparison from the exact two positions. Free-form
            # rationales can add an unsupported common objective or causal link.
            contrast = f"前者{proposal.left.position}，后者{proposal.right.position}。"
            checks.append(
                GeneratedClaim(
                    text=f"两段原文都明确涉及{proposal.topic}，{label}。{contrast}",
                    evidence_ids=ids,
                )
            )
            candidates.append(
                DisputeFinding(
                    origin="semantic",
                    topic=proposal.topic,
                    kind=proposal.kind,
                    explanation=contrast,
                    sides=tuple(
                        DisputeSide(position=side.position, source=sources[side.id])
                        for side in sides
                    ),
                )
            )
        if not checks:
            return "checked", [], len(proposals)
        verdicts = validate_verdicts(
            {"verdicts": await provider.review_claims(checks, list(audit_sources.values()))},
            len(checks),
        )
        accepted = [
            row
            for i, row in enumerate(candidates)
            if all(v["status"] == "supported" for v in verdicts[i * 3 : i * 3 + 3])
        ]
        return "checked", accepted, len(proposals) - len(accepted)
    except (LLMConfigurationError, LLMResponseError):
        return "unavailable", [], 0


def local_scan(
    db: Session,
    documents: list[Document],
    semantic: bool = False,
    relevant: Callable[[str], bool] | None = None,
):
    counts, signals = {}, {}
    excerpts = []
    for doc in documents:
        counts[doc.id], signals[doc.id], sentences = _collect(db, doc, semantic, relevant)
        excerpts.extend(sentences)
    findings = []
    skipped = 0
    for a, b in combinations(documents, 2):
        if same_work(a, b):
            skipped += 1
            continue
        for topic in sorted(signals[a.id].keys() & signals[b.id].keys()):
            left, right = signals[a.id][topic], signals[b.id][topic]
            candidates = []
            for first, second in product(left, right):
                outcome = _classify(first, second)
                if outcome:
                    kind, explanation = outcome
                    candidates.append(
                        DisputeFinding(
                            topic=first.topic,
                            kind=kind,
                            explanation=explanation,
                            sides=(
                                DisputeSide(position=first.position, source=left[first]),
                                DisputeSide(position=second.position, source=right[second]),
                            ),
                        )
                    )
            if candidates:
                findings.append(min(candidates, key=lambda row: PRIORITY[row.kind]))
    return counts, skipped, findings, excerpts


async def discover_disputes(
    db: Session, documents: list[Document], *, semantic: bool = False
) -> DisputeReport:
    counts, skipped, findings, excerpts = await run_in_threadpool(
        local_scan, db, documents, semantic
    )
    status = "off"
    filtered = 0
    if semantic:
        if skipped == len(documents) * (len(documents) - 1) // 2:
            status = "insufficient"
        else:
            status, additions, filtered = await _semantic_pairs(documents, excerpts, findings)
            findings.extend(additions)
    findings.sort(key=lambda row: PRIORITY[row.kind])
    visible = findings[:12]
    for number, finding in enumerate(visible, 1):
        for label, side in zip(("A", "B"), finding.sides, strict=True):
            side.source = side.source.model_copy(update={"evidence_id": f"D{number}{label}"})
    return DisputeReport(
        filtered_count=filtered,
        semantic_status=status,
        findings=visible,
        scanned_chunks=counts,
        skipped_pairs=skipped,
        truncated=len(visible) < len(findings),
    )
