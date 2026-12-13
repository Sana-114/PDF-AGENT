from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.agent import AgentTraceStep, EvidenceAnchor

ComparisonRelation = Literal[
    "agreement",
    "difference",
    "conflict",
    "single_source",
    "unclassified",
]


class ComparisonScope(BaseModel):
    document_ids: list[str] = Field(min_length=2, max_length=6)

    @field_validator("document_ids")
    @classmethod
    def deduplicate_document_ids(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(item.strip() for item in value if item.strip()))

    @model_validator(mode="after")
    def require_two_distinct_documents(self) -> "ComparisonScope":
        if len(self.document_ids) < 2:
            raise ValueError("跨论文对比至少需要两篇不同文献。")
        return self


class CrossPaperComparisonRequest(ComparisonScope):
    question: str = Field(min_length=2, max_length=4000)
    evidence_per_document: int = Field(default=5, ge=1, le=6)

    @field_validator("question")
    @classmethod
    def normalize_question(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("对比问题不能为空。")
        return cleaned


class DisputeRequest(ComparisonScope):
    semantic: bool = False


class DisputeSide(BaseModel):
    position: str
    source: EvidenceAnchor


class DisputeFinding(BaseModel):
    origin: Literal["local", "semantic"] = "local"
    topic: str
    kind: Literal["direction", "conditions", "method"]
    explanation: str
    sides: tuple[DisputeSide, DisputeSide]


class DisputeReport(BaseModel):
    filtered_count: int = Field(default=0, ge=0)
    semantic_status: Literal["off", "unavailable", "insufficient", "checked"] = "off"
    findings: list[DisputeFinding]
    scanned_chunks: dict[str, int]
    skipped_pairs: int
    truncated: bool


class FeasibilityRequest(ComparisonScope):
    idea: str = Field(min_length=2, max_length=400)

    @field_validator("idea", mode="before")
    @classmethod
    def strip_idea(cls, value):
        return value.strip() if isinstance(value, str) else value


class RelatedPaperRequest(FeasibilityRequest):
    document_ids: list[str] = Field(min_length=2, max_length=100)


class TopicMatch(BaseModel):
    terms: list[str]
    source: EvidenceAnchor


class RelatedPaper(TopicMatch):
    contrast_topic: str | None = None


class ResearchLead(BaseModel):
    status: Literal["open", "possibly_addressed", "confirmed_addressed", "evidence_addressed"]
    source: EvidenceAnchor
    progress: list[EvidenceAnchor]


class ExperimentPlan(BaseModel):
    comparison: str
    controls: str
    measurement: str


class HypothesisPreview(BaseModel):
    evidence_ids: list[str]
    digest: str


class HypothesisRequest(FeasibilityRequest):
    hypothesis: str = Field(min_length=5, max_length=400)
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")

    @field_validator("hypothesis", mode="before")
    @classmethod
    def strip_hypothesis(cls, value):
        return value.strip() if isinstance(value, str) else value


class HypothesisFinding(BaseModel):
    evidence_id: str
    relation: Literal["supports", "counterexample", "different_conditions"]
    reason: str


class HypothesisReport(BaseModel):
    status: Literal["checked", "unavailable", "insufficient"]
    findings: list[HypothesisFinding] = Field(default_factory=list)
    withheld: int = 0
    scope_excluded: int = 0
    missing_scope: list[str] = Field(default_factory=list)


class FeasibilityReport(BaseModel):
    preview: HypothesisPreview
    terms: list[str]
    matches: list[TopicMatch]
    directions: list[ResearchLead]
    contrasts: list[DisputeFinding]
    citations: list[EvidenceAnchor]
    experiment: ExperimentPlan | None
    skipped_versions: list[str]
    missing_text: list[str]


class ComparisonPaperRead(BaseModel):
    document_id: str
    title: str
    evidence_ids: list[str]
    evidence_count: int
    candidate_count: int = 0
    evidence_page_count: int = 0
    source_types: list[str] = Field(default_factory=list)
    coverage: Literal["supported", "no_evidence"]


class ComparisonClaimRead(BaseModel):
    text: str
    dimension: str = "综合"
    relation: ComparisonRelation
    evidence_ids: list[str]
    document_ids: list[str]


class ComparisonMatrixCellRead(BaseModel):
    document_id: str
    title: str
    status: Literal["cited", "not_cited"]
    evidence_ids: list[str] = Field(default_factory=list)
    summary: str = ""


class ComparisonMatrixRowRead(BaseModel):
    dimension: str
    relation: ComparisonRelation
    statement: str
    cells: list[ComparisonMatrixCellRead]


class ComparisonAuditRead(BaseModel):
    generated_claim_count: int = 0
    accepted_claim_count: int = 0
    rejected_claim_count: int = 0
    derived_claim_count: int = 0
    published_claim_citation_coverage: float = Field(default=0.0, ge=0.0, le=1.0)
    evidence_utilization: float = Field(default=0.0, ge=0.0, le=1.0)
    referenced_document_count: int = 0
    cross_document_claim_count: int = 0
    rejection_reasons: list[str] = Field(default_factory=list)


class ComparisonStatsRead(BaseModel):
    agreement_count: int = 0
    difference_count: int = 0
    conflict_count: int = 0
    single_source_count: int = 0
    unclassified_count: int = 0
    supported_document_count: int = 0


class CrossPaperComparisonRead(BaseModel):
    question: str
    answer: str
    papers: list[ComparisonPaperRead]
    claims: list[ComparisonClaimRead]
    matrix: list[ComparisonMatrixRowRead] = Field(default_factory=list)
    evidence: list[EvidenceAnchor]
    stats: ComparisonStatsRead
    audit: ComparisonAuditRead = Field(default_factory=ComparisonAuditRead)
    insufficient_evidence: bool
    provider: str
    model: str | None = None
    trace: list[AgentTraceStep] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
