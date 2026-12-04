"""Compare the reporting conditions of two user-selected measurements."""

import json
import re
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.chunk import DocumentChunk
from app.schemas.agent import EvidenceAnchor
from app.services.paper_comparison import ComparisonRetriever
from app.services.text_features import infer_source_type

Metric = Literal["bleu", "parameters"]
State = Literal["comparable", "conflict", "insufficient"]
FIELDS = {"bleu": ("翻译方向", "测试集", "评分配置"), "parameters": ("参数口径",)}


class ReviewRequest(BaseModel):
    document_ids: tuple[str, str]
    metric: Metric
    question: str = Field(default="", max_length=4000)

    @model_validator(mode="after")
    def distinct(self):
        if self.document_ids[0] == self.document_ids[1]:
            raise ValueError("请选择两篇不同的论文")
        return self


class Observation(BaseModel):
    value: str
    excerpt: str
    conditions: dict[str, str]
    source: EvidenceAnchor
    condition_sources: list[EvidenceAnchor] = Field(default_factory=list)


class Finding(BaseModel):
    status: State
    reason: str
    wording: str


class ReviewResult(BaseModel):
    groups: list[list[Observation]]
    verdicts: list[list[Finding]]
    supplemented: list[bool]


NUMBER = r"(?<![\w.,≲<>≈~−-])\d+(?:\.\d+)?"
PARAM = re.compile(
    rf"({NUMBER})\s*(billion|million|[BM])[-\s]+(?:(total|trainable|active|activated)\s+)?parameters?\b"
    rf"|({NUMBER})\s*(billion|million|[BM])\s+(activated|active) "
    r"(?:for|per) (?:each |every )?token",
    re.I,
)
SCORE = re.compile(rf"({NUMBER})\s+BLEU\b|\bBLEU score (?:of|is|was)\s+({NUMBER})", re.I)
LANG = {"en": "EN", "english": "EN", "de": "DE", "german": "DE", "fr": "FR", "french": "FR"}
LANGUAGE = "|".join(LANG)
DIRECTION = re.compile(rf"\b({LANGUAGE})\s*(?:[-→]\s*(?:to\s*-\s*)?|\s+to\s+)({LANGUAGE})\b", re.I)
TESTSET = re.compile(r"\bnewstest[- ]?(\d{4})\b", re.I)
# Require the full standard signature. Tokenizer alone does not identify the metric.
SIGNATURE = re.compile(
    r"\bnrefs:\d+\|case:\w+\|eff:\w+\|tok:[\w.-]+\|smooth:[\w.-]+\|version:\d+(?:\.\d+)+", re.I
)
TABLE_ID = re.compile(r"\bTable\s+(\d+)\b", re.I)
NON_RESULT = re.compile(
    r"(?:over|under|than|about|around|approximately|up to|at least|by|[~≈<>+-])\s*$", re.I
)


def unique(values):
    items = set(values)
    return items.pop() if len(items) == 1 else ""


def bleu_conditions(text):
    return {
        k: v
        for k, v in {
            "翻译方向": unique(
                f"{LANG[a.lower()]}→{LANG[b.lower()]}" for a, b in DIRECTION.findall(text)
            ),
            "测试集": unique("newstest" + n for n in TESTSET.findall(text)),
            "评分配置": unique(SIGNATURE.findall(text)),
        }.items()
        if v
    }


def measurements(anchor, metric):
    if anchor.source_type in {"figure", "formula", "reference"}:
        return
    if anchor.source_type == "table":
        if metric == "bleu":
            yield from table_scores(anchor.quote)
        return
    text = re.sub(r"\s+", " ", anchor.quote).strip()
    for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])|[;；。]", text):
        if metric == "parameters":
            for m in PARAM.finditer(sentence):
                prefix = sentence[: m.start()]
                if NON_RESULT.search(prefix) or re.search(
                    r"\d+\s*(?:[BM]|billion|million)?\s*(?:to|[-–])\s*$", prefix, re.I
                ):
                    continue
                n, unit, kind = m.groups()[:3] if m[1] else m.groups()[3:]
                scope = {
                    "total": "总参数",
                    "trainable": "可训练参数",
                    "active": "激活参数",
                    "activated": "激活参数",
                }.get((kind or "").lower())
                if (
                    not scope
                    and re.search(r"\bmodel with\s*$", prefix, re.I)
                    and not re.match(
                        r"\s+(?:per|in each|in the|excluding|without|"
                        r"active|activated|trained|frozen)\b",
                        sentence[m.end() :],
                        re.I,
                    )
                ):
                    scope = "总参数"
                yield n + unit[0].upper(), sentence, {"参数口径": scope} if scope else {}
        else:
            # Improvements in the same sentence are not additional absolute scores.
            part = re.split(r",\s*(?:improving|outperforming|surpassing)\b", sentence, flags=re.I)[
                0
            ]
            matches = list(SCORE.finditer(part))
            if len(matches) != 1:
                continue
            m = matches[0]
            if (
                NON_RESULT.search(part[: m.start()])
                or re.search(
                    r"(?:gain|increase|improvement|drop|loss|difference)(?:\s+of)?\s*$",
                    part[: m.start()],
                    re.I,
                )
                or re.match(
                    r"\s*(?:points? (?:better|higher|lower)|improvement|gain)",
                    part[m.end() :],
                    re.I,
                )
            ):
                continue
            value = m[1] or m[2]
            if Decimal(value) <= 100:
                yield value, part, bleu_conditions(part)


def table_scores(text):
    rows = [
        [c.strip() for c in line.strip().strip("|").split("|")]
        for line in text.splitlines()
        if line.lstrip().startswith("|")
    ]
    metric_rows = [i for i, row in enumerate(rows) if "BLEU" in [c.upper() for c in row]]
    if len(metric_rows) != 1:
        return
    index = metric_rows[0]
    if index + 1 >= len(rows):
        return
    header = rows[index]
    start = [c.upper() for c in header].index("BLEU")
    end = next((i for i in range(start + 1, len(header)) if header[i]), len(header))
    tasks = rows[index + 1]
    for col in range(start, min(end, len(tasks))):
        cond = bleu_conditions(tasks[col])
        if "翻译方向" not in cond:
            continue
        for row in rows[index + 2 :]:
            if col >= len(row) or not row[0] or not re.fullmatch(r"\d+(?:\.\d+)?", row[col]):
                continue
            if Decimal(row[col]) <= 100:
                yield row[col], f"{row[0]} · {tasks[col]} · {row[col]} BLEU", cond


def judge(metric, left, right):
    differences, missing = [], []
    for field in FIELDS[metric]:
        a, b = left.conditions.get(field), right.conditions.get(field)
        if a and b and a != b:
            differences.append(f"{field}不同（{a} / {b}）")
        elif not a or not b:
            missing.append(field)
    label = " BLEU" if metric == "bleu" else " 参数"
    wording = "；".join(
        f"《{o.source.document_title}》第 {o.source.page_number} 页所选记录为 {o.value}{label}"
        for o in (left, right)
    )
    if differences:
        reason = "、".join(differences)
        return Finding(
            status="conflict",
            reason=reason,
            wording=wording + f"。两项记录的{reason}，应分别报告。",
        )
    if missing:
        return Finding(
            status="insufficient",
            reason="尚缺可对应到数值的" + "、".join(missing),
            wording=wording + "，现有证据不足以给出排名。",
        )

    def magnitude(row):
        if metric == "bleu":
            return Decimal(row.value)
        return Decimal(row.value[:-1]) * {"M": 10**6, "B": 10**9}[row.value[-1]]

    a, b = magnitude(left), magnitude(right)
    relation = "前者数值较高" if a > b else "后者数值较高" if b > a else "两者数值相同"
    scope = "、".join(left.conditions[k] for k in FIELDS[metric])
    return Finding(
        status="comparable",
        reason="所核对的" + "、".join(FIELDS[metric]) + "一致",
        wording=wording + f"。按相同口径（{scope}），{relation}。",
    )


def add_table_settings(row, anchors):
    """Only propagate an explicit universal protocol for the same numbered table."""
    if row.source.source_type != "table":
        return
    number = unique(TABLE_ID.findall(row.source.quote))
    if not number:
        return
    facts = {}
    for anchor in anchors:
        if anchor.document_id != row.source.document_id or anchor.source_type not in {
            "text",
            "table",
        }:
            continue
        for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])|[\n;]", anchor.quote):
            if set(TABLE_ID.findall(sentence)) != {number}:
                continue
            if not re.search(rf"\ball BLEU scores in Table\s+{number}\b", sentence, re.I):
                continue
            if re.search(r"\b(?:except|unless|not|excluding|however|but)\b", sentence, re.I):
                continue
            for key, value in bleu_conditions(sentence).items():
                if key != "翻译方向":
                    facts.setdefault(key, {})[value] = anchor
    for key, candidates in facts.items():
        if len(candidates) == 1 and key not in row.conditions:
            value, source = next(iter(candidates.items()))
            row.conditions[key] = value
            if source not in row.condition_sources:
                row.condition_sources.append(source)


def parameter_targets(question):
    # Treat "175B" and "175 billion" as the same reported quantity.
    matches = re.findall(
        r"(?<![\w.])(\d{1,9}(?:\.\d{1,6})?)\s*(billion|million|[BM])(?![A-Za-z])", question, re.I
    )
    return list(dict.fromkeys((str(Decimal(n).normalize()), u[0].upper()) for n, u in matches))[:4]


def parameter_chunks(db, doc, targets):
    # SQL narrows the search. The measurement parser still verifies the number AND unit in context.
    digits = [format(Decimal(n), "f") for n, _ in targets]
    stmt = (
        select(DocumentChunk)
        .where(
            DocumentChunk.document_id == doc, or_(*(DocumentChunk.text.contains(n) for n in digits))
        )
        .order_by(DocumentChunk.chunk_index)
    )
    counts = dict.fromkeys(targets, 0)
    for chunk in db.scalars(stmt.execution_options(yield_per=64)):
        blocks = json.loads(chunk.block_ids_json)
        anchor = EvidenceAnchor(
            document_id=doc,
            chunk_id=chunk.id,
            evidence_id=chunk.id,
            page_number=chunk.page_number,
            section=chunk.section,
            block_ids=blocks,
            bbox=json.loads(chunk.bbox_json) if chunk.bbox_json else None,
            quote=chunk.text,
            source_type=infer_source_type(chunk.section, blocks),
            retrieval_mode="local_context",
            score=0,
        )
        found = {
            (str(Decimal(value[:-1]).normalize()), value[-1])
            for value, _, _ in measurements(anchor, "parameters")
        }
        eligible = [t for t in found if t in counts and counts[t] < 4]
        if eligible:
            yield anchor
            for target in eligible:
                counts[target] += 1
        if min(counts.values()) >= 4:
            break


def _paper_records(request, title, doc, retriever, query, followup, db):
    unique_rows = {}
    anchors = []

    def collect(candidates):
        for anchor in candidates:
            if anchor.document_id != doc:
                continue
            anchors.append(anchor)
            for value, excerpt, conditions in measurements(anchor, request.metric):
                key = (value, excerpt, tuple(sorted(conditions.items())))
                if key not in unique_rows:
                    unique_rows[key] = Observation(
                        value=value,
                        excerpt=excerpt,
                        conditions=conditions,
                        source=anchor.model_copy(update={"document_title": title}),
                    )

    def search(terms):
        return retriever.search(terms + " " + request.question, document_ids=[doc], top_k=12)

    initial = search(query)
    targets = parameter_targets(request.question) if request.metric == "parameters" else []
    if db is not None and targets:
        collect(parameter_chunks(db, doc, targets))
    collect(initial)
    incomplete = not unique_rows or any(
        len(o.conditions) < len(FIELDS[request.metric]) for o in unique_rows.values()
    )
    if incomplete:
        collect(search(followup))
    if request.metric == "bleu":
        for row in unique_rows.values():
            add_table_settings(row, anchors)

    def priority(row):
        requested = bool(
            targets and (str(Decimal(row.value[:-1]).normalize()), row.value[-1]) in targets
        )
        return (not requested, -len(row.conditions))

    return sorted(unique_rows.values(), key=priority)[:16], incomplete


def review(
    request: ReviewRequest,
    titles: dict[str, str],
    retriever: ComparisonRetriever,
    db: Session | None = None,
):
    groups, supplemented = [], []
    query, followup = {
        "bleu": (
            "BLEU translation score",
            "BLEU table newstest test set SacreBLEU tokenizer English German French",
        ),
        "parameters": (
            "model parameters billion million",
            "total parameters trainable parameters activated per token model size",
        ),
    }[request.metric]
    for doc in request.document_ids:
        records, searched = _paper_records(
            request, titles[doc], doc, retriever, query, followup, db
        )
        groups.append(records)
        supplemented.append(searched)
    return ReviewResult(
        groups=groups,
        supplemented=supplemented,
        verdicts=[[judge(request.metric, a, b) for b in groups[1]] for a in groups[0]],
    )
