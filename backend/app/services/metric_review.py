"""Compare the reporting conditions of two user-selected measurements."""

import json
import re
from decimal import Decimal
from time import perf_counter
from typing import Literal

from pydantic import BaseModel, Field, model_validator
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.chunk import DocumentChunk
from app.schemas.agent import AgentTraceStep, EvidenceAnchor
from app.services.evidence_trace import retrieval_summary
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
UNITS = r"trillion|billion|million|[TMB]|万亿|亿|百万"
FACTORS = {"T": 10**12, "B": 10**9, "M": 10**6, "万亿": 10**12, "亿": 10**8, "百万": 10**6}
QUANTITY = rf"(?<![a-zA-Z0-9_.])(?<![0-9],)(\d{{1,12}}(?:\.\d{{1,9}})?)\s*({UNITS})(?![a-zA-Z0-9_])"
PARAM = re.compile(
    rf"({NUMBER})\s*({UNITS})(?:[-\s]+(?:(total|trainable|active|activated)\s+)?parameters?\b"
    r"|\s+(?:are\s+)?(activated|active) (?:for|per) (?:each |every )?token\b)",
    re.I,
)
CHINESE_PARAM = re.compile(QUANTITY + r"\s*个?\s*(总|可训练|激活|单专家)?参数", re.I)
SCOPES = {
    "total": "总参数",
    "trainable": "可训练参数",
    "active": "激活参数",
    "activated": "激活参数",
    "per expert": "单专家参数",
    "总": "总参数",
    "可训练": "可训练参数",
    "激活": "激活参数",
    "单专家": "单专家参数",
}


def normalized_quantity(number, unit):
    unit = unit if unit in FACTORS else unit[0].upper()
    count = Decimal(number) * FACTORS[unit]
    for scale in ("T", "B", "M"):
        if count >= FACTORS[scale] or scale == "M":
            return format((count / FACTORS[scale]).normalize(), "f"), scale


def parameter_value(number, unit):
    return "".join(normalized_quantity(number, unit))


def parameter_scope(prefix, suffix, kind):
    if re.match(r"\s+(?:per|for each|in each|for every)\s+expert\b", suffix, re.I):
        return "单专家参数"
    if re.search(r"(?:每个专家|单个专家)(?:有|包含|拥有)?\s*$", prefix):
        return "单专家参数"
    if kind:
        return SCOPES[kind.lower()]
    if re.match(
        r"\s+(?:per|in|for|excluding|without|active|activated|trained|frozen)\b", suffix, re.I
    ):
        return None
    if re.search(r"\bmodel with\s*$|总参数(?:量)?(?:为|是)?\s*$", prefix, re.I):
        return "总参数"
    return None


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
        else:
            yield from table_parameters(anchor.quote)
        return
    text = re.sub(r"\s+", " ", anchor.quote).strip()
    for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])|[;；。]", text):
        if metric == "parameters":
            for pattern in (PARAM, CHINESE_PARAM):
                for match in pattern.finditer(sentence):
                    prefix = sentence[: match.start()]
                    if NON_RESULT.search(prefix) or re.search(
                        rf"\d+\s*(?:{UNITS})?\s*(?:to|[-–])\s*$|(?:约|超过|少于|至多|至少)\s*$",
                        prefix,
                        re.I,
                    ):
                        continue
                    kind = next((k for k in match.groups()[2:] if k), None)
                    scope = parameter_scope(prefix, sentence[match.end() :], kind)
                    value = parameter_value(match[1], match[2])
                    yield value, sentence, {"参数口径": scope} if scope else {}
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


def table_rows(text):
    return [
        [c.strip() for c in line.strip().strip("|").split("|")]
        for line in text.splitlines()
        if line.lstrip().startswith("|")
    ]


def table_parameters(text):
    # Accept only a named parameter column and its own cell or header unit.
    rows = table_rows(text)
    if not rows:
        return
    for col, header in enumerate(rows[0]):
        field = re.fullmatch(
            rf"(?:(total|active|activated|trainable|per expert)\s+)?(?:params?\.?|parameters?)"
            rf"(?:\s*\(({UNITS})\))?",
            header,
            re.I,
        )
        if not field:
            continue
        for row in rows[1:]:
            if col >= len(row) or not row[0]:
                continue
            cell = re.fullmatch(rf"(\d+(?:\.\d+)?)\s*({UNITS})?", row[col], re.I)
            if not cell or not (cell[2] or field[2]):
                continue
            if (
                cell[2]
                and field[2]
                and parameter_value("1", cell[2]) != parameter_value("1", field[2])
            ):
                continue
            value = parameter_value(cell[1], cell[2] or field[2])
            scope = SCOPES.get((field[1] or "").lower())
            yield value, f"{row[0]} · {header} · {row[col]}", {"参数口径": scope} if scope else {}


def table_scores(text):
    rows = table_rows(text)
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

    conclusion = comparison_conclusion(metric, left, right)
    return Finding(
        status="comparable",
        reason="所核对的" + "、".join(FIELDS[metric]) + "一致",
        wording=wording + "。" + conclusion,
    )


def comparison_conclusion(metric, left, right):
    def magnitude(row):
        if metric == "bleu":
            return Decimal(row.value)
        return Decimal(row.value[:-1]) * FACTORS[row.value[-1]]

    a, b = magnitude(left), magnitude(right)
    relation = "前者数值较高" if a > b else "后者数值较高" if b > a else "两者数值相同"
    scope = "、".join(left.conditions[k] for k in FIELDS[metric])
    return f"按相同口径（{scope}），{relation}。"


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
    matches = re.findall(QUANTITY, question, re.I)
    return list(dict.fromkeys(normalized_quantity(n, unit) for n, unit in matches))[:4]


def parameter_chunks(db, doc, targets):
    # Prefilter equivalent spellings, then verify the exact scaled value in context.
    digits = {
        format((Decimal(n) * FACTORS[unit] / factor).normalize(), "f")
        for n, unit in targets
        for factor in set(FACTORS.values())
    }
    # The abstract often states the primary model size even when the user
    # asks a qualitative question and supplies no number.
    match = (
        or_(*(DocumentChunk.text.contains(n) for n in digits))
        if targets
        else DocumentChunk.page_number == 1
    )
    stmt = (
        select(DocumentChunk)
        .where(DocumentChunk.document_id == doc, match)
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
        found = {(value[:-1], value[-1]) for value, _, _ in measurements(anchor, "parameters")}
        if not targets:
            if found:
                yield anchor
            continue
        eligible = [t for t in found if t in counts and counts[t] < 4]
        if eligible:
            yield anchor
            for target in eligible:
                counts[target] += 1
        if min(counts.values()) >= 4:
            break


def _paper_records(request, title, doc, retriever, query, followup, db, trace):
    started = perf_counter()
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
    if db is not None and request.metric == "parameters":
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
        requested = bool(targets and (row.value[:-1], row.value[-1]) in targets)
        return (not requested, -len(row.conditions))

    records = sorted(unique_rows.values(), key=priority)[:16]
    if trace is not None:
        search = "初检和补充检索" if incomplete else "初检"
        trace.append(
            AgentTraceStep(
                skill="search_evidence",
                status="ok" if records else "insufficient",
                summary=f"《{title}》{search}。" + retrieval_summary(anchors)
                + f"去重后保留 {len(records)} 条数值记录。",
                duration_ms=round((perf_counter() - started) * 1000),
            )
        )
    return records, incomplete


def review(
    request: ReviewRequest,
    titles: dict[str, str],
    retriever: ComparisonRetriever,
    db: Session | None = None,
    *,
    trace: list[AgentTraceStep] | None = None,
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
            request, titles[doc], doc, retriever, query, followup, db, trace
        )
        groups.append(records)
        supplemented.append(searched)
    return ReviewResult(
        groups=groups,
        supplemented=supplemented,
        verdicts=[[judge(request.metric, a, b) for b in groups[1]] for a in groups[0]],
    )
