"""Bound the opt-in check to the exact excerpts in the local preview."""

import hashlib
import json
import re
import unicodedata
from collections import Counter

from app.core.future_work import is_future_plan
from app.llm import get_llm_provider
from app.llm.base import GeneratedClaim, LLMConfigurationError, LLMResponseError
from app.llm.claim_review import validate_verdicts
from app.models.document import Document
from app.schemas.agent import EvidenceAnchor
from app.schemas.comparison import (
    DisputeFinding,
    HypothesisFinding,
    HypothesisPreview,
    HypothesisReport,
    TopicMatch,
)

AUDIT = {
    "supports": "在假设限定的范围内，这段原文直接支持该假设的完整陈述。",
    "counterexample": "这段原文在假设适用范围内直接给出与假设不相容的事实，构成反例。",
    "different_conditions": "原文研究相关问题，但明确的比较条件与假设不同。",
}


# Require explicit named evaluation scopes within the same excerpt. A match
# permits review but cannot establish comparability. Keep dataset variants distinct.
IDENTIFIER = r"[A-Za-z][A-Za-z0-9]*(?:[-_.][A-Za-z0-9]+)*"
SCOPES = re.compile(
    rf"(?:在\s*|\bon\s+(?:(?:the|datasets?)\s+)?)"
    rf"(?P<names>{IDENTIFIER}(?:\s*(?:、|和|与|\band\b)\s*{IDENTIFIER})*)"
    r"(?=\s*(?:数据集|测试集|基准|上)|[^a-zA-Z0-9_.-]|[.]?$)",
    re.I,
)


def _named_scopes(text: str) -> set[str]:
    scopes = set()
    for match in SCOPES.finditer(unicodedata.normalize("NFKC", text)):
        for name in re.findall(IDENTIFIER, match["names"]):
            if any(c.isupper() or c.isdigit() for c in name[1:]):
                scopes.add(name)
    return scopes


def _covers_scope(names: set[str], quote: str) -> bool:
    tokens = re.findall(IDENTIFIER, unicodedata.normalize("NFKC", quote).casefold())
    return all(name.casefold() in tokens for name in names)


def hypothesis_sources(
    contrasts: list[DisputeFinding], matches: list[TopicMatch]
) -> list[EvidenceAnchor]:
    # Keep a single passage from each overlapping chunk. Prioritize the paired
    # evidence, then include individual topic matches. Never send plans or references.
    sources = []
    seen = set()
    counts = Counter()
    candidates = [side.source for row in contrasts for side in row.sides]
    candidates.extend(m.source for m in matches)
    for item in candidates:
        key = (item.document_id, item.chunk_id)
        if key in seen or counts[item.document_id] >= 2 or is_future_plan(item.quote):
            continue
        if item.source_type not in {"abstract", "text"} or not 12 <= len(item.quote) <= 700:
            continue
        seen.add(key)
        counts[item.document_id] += 1
        sources.append(item)
    return sources


def preview_evidence(
    idea: str, documents: list[Document], sources: list[EvidenceAnchor]
) -> HypothesisPreview:
    scope = [
        idea,
        [d.id for d in documents],
        [[s.evidence_id, s.document_id, s.chunk_id, s.page_number, s.quote] for s in sources],
    ]
    digest = hashlib.sha256(json.dumps(scope, ensure_ascii=False).encode()).hexdigest()
    return HypothesisPreview(evidence_ids=[s.evidence_id for s in sources], digest=digest)


async def check_hypothesis(hypothesis: str, sources: list[EvidenceAnchor]) -> HypothesisReport:
    if not sources:
        return HypothesisReport(status="insufficient")
    aliases = {f"E{i}": source for i, source in enumerate(sources, 1)}
    try:
        provider = get_llm_provider()
        if not all(
            callable(getattr(provider, name, None))
            for name in ("classify_hypothesis", "review_claims")
        ):
            return HypothesisReport(status="unavailable")
        rows = await provider.classify_hypothesis(
            hypothesis, [{"id": k, "text": s.quote} for k, s in aliases.items()]
        )
        if len(rows) != len(aliases) or {r.id for r in rows} != set(aliases):
            raise LLMResponseError("原句编号重复或核查范围不完整。")
        names = _named_scopes(hypothesis)
        missing = sorted(
            name for name in names if not any(_covers_scope({name}, s.quote) for s in sources)
        )
        candidates = []
        excluded = 0
        for row in rows:
            if row.relation == "insufficient":
                continue
            if row.relation != "different_conditions" and not _covers_scope(
                names, aliases[row.id].quote
            ):
                excluded += 1
                continue
            candidates.append(row)
        if not candidates:
            return HypothesisReport(
                status="checked", scope_excluded=excluded, missing_scope=missing
            )
        # Audit the directional inference as well as the reason. A true
        # paraphrase of a passage cannot rescue an unsupported classification.
        claims = [
            GeneratedClaim(
                text=f"待检验假设「{hypothesis}」。核查结论为{AUDIT[r.relation]}依据为{r.reason}",
                evidence_ids=[r.id],
            )
            for r in candidates
        ]
        anchors = [
            EvidenceAnchor(
                evidence_id=r.id,
                document_id=r.id,
                page_number=aliases[r.id].page_number,
                quote=aliases[r.id].quote,
                score=0,
            )
            for r in candidates
        ]
        verdicts = validate_verdicts(
            {"verdicts": await provider.review_claims(claims, anchors)}, len(claims)
        )
        findings = [
            HypothesisFinding(
                evidence_id=aliases[row.id].evidence_id, relation=row.relation, reason=row.reason
            )
            for row, verdict in zip(candidates, verdicts, strict=True)
            if verdict["status"] == "supported"
        ]
        return HypothesisReport(
            status="checked",
            findings=findings,
            withheld=len(candidates) - len(findings),
            scope_excluded=excluded,
            missing_scope=missing,
        )
    except (LLMConfigurationError, LLMResponseError):
        return HypothesisReport(status="unavailable")
