import json
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.routes.agent import router
from app.core.config import settings
from app.core.database import Base, get_db
from app.llm.deepseek_responses import DeepSeekResponsesProvider
from app.models.chunk import DocumentChunk
from app.models.document import Document
from app.schemas.agent import EvidenceAnchor
from app.services import dispute_discovery, evidence_review, hypothesis
from app.services.research_feasibility import _concepts, _hits

LEFT = "We employ a residual connection followed by layer normalization."
RIGHT = "Pre-LN places the layer normalization inside the residual branch."
GOAL = "We plan to investigate layer normalization under different learning rates."


@pytest.fixture
def analyze(tmp_path, monkeypatch):
    def no_provider():
        pytest.fail("local analysis must not use a model provider")

    monkeypatch.setattr(hypothesis, "get_llm_provider", no_provider)
    monkeypatch.setattr(evidence_review, "get_llm_provider", no_provider)
    monkeypatch.setattr(dispute_discovery, "get_llm_provider", no_provider)
    monkeypatch.setattr(settings, "parsed_dir", tmp_path)
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    app = FastAPI()
    app.include_router(router)

    def session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = session
    with Session(engine) as db:
        for i, (key, text) in enumerate(
            [
                ("left", LEFT),
                ("right", RIGHT),
                ("copy", LEFT),
                ("other", "We use QLoRA for dialogue prediction."),
                ("refs", "We use layer normalization in these models."),
                ("plan", "Our method works well. " + GOAL),
                ("lora", "Using LoRA, adapting both Wq and Wv gives the best performance."),
                (
                    "qlora",
                    "With LoRA on query and value projections "
                    "we cannot match full fine-tuning performance.",
                ),
                ("partial", "We use LoRA for dialogue prediction."),
                ("up", "Dropout improves accuracy on WikiSQL."),
                ("down", "Dropout reduces accuracy on WikiSQL."),
            ],
            start=1,
        ):
            title = "Research paper " + key
            db.add(
                Document(
                    id=key,
                    title=title,
                    original_filename=key + ".pdf",
                    storage_key=key,
                    sha256=key,
                    size_bytes=1,
                    status="ready",
                    arxiv_version={"left": 7, "copy": 1}.get(key),
                    arxiv_id={"left": "1706.03762v7", "copy": "1706.03762v1"}.get(key),
                )
            )
            db.flush()
            db.add(
                DocumentChunk(
                    document_id=key,
                    chunk_index=0,
                    page_number=i,
                    text=text,
                    char_count=len(text),
                    section="References" if key == "refs" else "Methods",
                    block_ids_json=json.dumps([key]),
                    bbox_json="[10,20,50,90]",
                )
            )
            if key == "plan":
                parsed = {
                    "title": title,
                    "pages": [
                        {
                            "page_number": i,
                            "blocks": [
                                {
                                    "block_id": key,
                                    "text": text,
                                    "type": "text",
                                    "bbox": [10, 20, 50, 90],
                                },
                            ],
                        }
                    ],
                }
                (tmp_path / (key + ".json")).write_text(json.dumps(parsed), encoding="utf8")
        db.commit()
    with TestClient(app) as client:

        def post(idea, ids=("left", "right")):
            return client.post("/compare/feasibility", json={"idea": idea, "document_ids": ids})

        post.related = lambda **payload: client.post("/compare/related", json=payload)
        post.check = lambda **payload: client.post("/compare/hypothesis", json=payload)
        yield post
    engine.dispose()


def test_protocol_is_bound_to_anchored_contrast(analyze):
    result = analyze("层归一化与预热", ["right", "left", "other"]).json()
    assert [m["source"]["document_id"] for m in result["matches"]] == ["right", "left"]
    assert result["matches"][1]["source"]["quote"] == LEFT
    assert result["matches"][0]["source"]["page_number"] == 2
    assert result["matches"][0]["source"]["bbox"] == [10, 20, 50, 90]
    assert "Pre-LN" in result["experiment"]["comparison"]
    assert len(result["contrasts"]) == 1
    assert "预热" not in result["matches"][0]["terms"]


@pytest.mark.parametrize("idea", ["LayerNorm 量化", "LayerNorm 延迟", "LoRA", "量子纠缠测量"])
def test_no_protocol_for_unrelated_or_partial_match(analyze, idea):
    result = analyze(idea, ["left", "right", "other"]).json()
    assert not result["contrasts"] and result["experiment"] is None
    if "LayerNorm" not in idea:
        assert result["matches"] == []


def test_only_the_plan_sentence_is_a_lead(analyze):
    result = analyze("LayerNorm", ["plan", "refs"]).json()
    assert not result["matches"]
    assert result["missing_text"] == ["refs"]
    (lead,) = result["directions"]
    assert lead["source"]["quote"] == GOAL
    assert lead["source"]["block_ids"] == ["plan"]
    assert lead["status"] == "open"
    assert result["experiment"] is None


def test_versions_are_not_independent(analyze):
    result = analyze("LayerNorm", ["left", "copy"]).json()
    assert result["skipped_versions"] == ["copy"]
    assert len(result["matches"]) == 1
    assert result["experiment"] is None


def test_unseen_topic_with_opposing_effects(analyze):
    result = analyze("Dropout 准确率", ["up", "down", "left", "right"]).json()
    assert len(result["contrasts"]) == 1
    assert "Dropout" in result["experiment"]["comparison"]
    assert [m["source"]["document_id"] for m in result["matches"]] == ["up", "down"]


def test_query_boundaries_and_grouped_aliases():
    terms = _concepts("LoRA量化与循环结构")
    assert not _hits(terms, "QLoRA is effective on the test set.")
    assert set(_hits(terms, "LoRA with quantized recurrent layers")) == {"lora", "量化", "循环"}


def test_strict_scope(analyze):
    assert analyze("   ").status_code == 422
    assert analyze(" a ").status_code == 422
    assert analyze("x" * 401).status_code == 422
    assert analyze("LoRA", ["left", "left"]).status_code == 422
    assert analyze("LoRA", ["left", "missing"]).status_code == 409


def test_control_variable_cannot_trigger_the_wrong_experiment(analyze):
    ids = ["lora", "qlora"]
    assert analyze("LoRA 投影", ids).json()["experiment"]
    result = analyze("LoRA 量化", ids).json()
    assert result["matches"] and not result["contrasts"]
    assert result["experiment"] is None


@pytest.mark.parametrize("included", [False, True])
def test_saved_progress_must_be_in_scope(analyze, monkeypatch, included):
    record = SimpleNamespace(
        excluded_from_recommendations=True,
        progress_evidence=[
            EvidenceAnchor(
                evidence_id="proof", document_id="left", quote=LEFT, page_number=1, score=1
            )
        ],
    )
    monkeypatch.setattr(evidence_review, "read_assessment", lambda db, key: record)
    (lead,) = analyze("LayerNorm", ["plan", "left" if included else "other"]).json()["directions"]
    assert lead["status"] == ("evidence_addressed" if included else "possibly_addressed")
    assert [a["quote"] for a in lead["progress"]] == ([LEFT] if included else [])


@pytest.fixture
def staged_check(analyze):
    scope = dict(idea="LayerNorm", document_ids=["left", "right"])
    preview = analyze("LayerNorm").json()["preview"]
    assert preview["evidence_ids"] == ["D1A", "D1B"]
    return dict(
        **scope, digest=preview["digest"], hypothesis="所有 Transformer 都在残差相加之后归一化。"
    )


def test_edited_scope_does_not_call_model(analyze, staged_check):
    for edit in [dict(idea="预热"), dict(document_ids=["right", "left"]), dict(digest="0" * 64)]:
        assert analyze.check(**(staged_check | edit)).status_code == 409
    for text in ["  ", "x" * 401]:
        assert analyze.check(**(staged_check | {"hypothesis": text})).status_code == 422


def test_preview_has_no_hidden_papers_or_reference_only_inputs(analyze, staged_check):
    ids = ["refs", "plan"]
    preview = analyze("LayerNorm", ids).json()["preview"]
    assert preview["evidence_ids"] == []
    response = analyze.check(**(staged_check | dict(document_ids=ids, digest=preview["digest"])))
    assert response.json()["status"] == "insufficient"


@pytest.fixture
def model_calls(monkeypatch, staged_check):
    provider = DeepSeekResponsesProvider(
        api_key="unused", model="local-test", base_url="https://example.invalid", timeout_seconds=1
    )
    calls = []
    choices = [
        dict(id="E2", relation="counterexample", reason="归一化位于残差分支内。"),
        dict(id="E1", relation="supports", reason="以单篇例子推断所有模型。"),
    ]
    audit = [
        dict(claim_index=1, status="uncertain", reason="例子不能证明全称命题。"),
        dict(claim_index=0, status="supported", reason="明确反例。"),
    ]

    async def complete(payload):
        calls.append(json.loads(payload["input"]))
        data = {"items": choices} if len(calls) == 1 else {"verdicts": audit}
        return {
            "output": [
                {"type": "message", "content": [{"type": "output_text", "text": json.dumps(data)}]}
            ]
        }

    monkeypatch.setattr(provider, "_post_response", complete)
    monkeypatch.setattr(hypothesis, "get_llm_provider", lambda: provider)
    return calls, choices, audit


def test_full_check_uses_only_preview_and_keeps_reviewed_findings(
    analyze, staged_check, model_calls
):
    calls, choices, _ = model_calls
    result = analyze.check(**staged_check).json()
    assert result == dict(
        status="checked",
        withheld=1,
        scope_excluded=0,
        missing_scope=[],
        findings=[dict(evidence_id="D1B", relation="counterexample", reason=choices[0]["reason"])],
    )
    assert len(calls) == 2
    assert calls[0] == dict(
        hypothesis=staged_check["hypothesis"],
        passages=[dict(id="E1", text=LEFT), dict(id="E2", text=RIGHT)],
    )
    first, second = calls[1]
    assert "反例" in first["statement"] and staged_check["hypothesis"] in first["statement"]
    assert [s["quote"] for s in first["selected_originals"]] == [RIGHT]
    assert [s["quote"] for s in second["selected_originals"]] == [LEFT]
    assert "Research paper" not in json.dumps(calls)


@pytest.mark.parametrize(
    "failure", ["duplicate", "unknown", "missing", "invalid_label", "extra", "audit"]
)
def test_no_partial_publication_or_retry(analyze, staged_check, model_calls, failure):
    calls, choices, audit = model_calls
    if failure == "duplicate":
        choices[0]["id"] = "E1"
    elif failure == "unknown":
        choices[0]["id"] = "E3"
    elif failure == "invalid_label":
        choices[0]["relation"] = "proven"
    elif failure == "extra":
        choices[0]["quote"] = "fabrication"
    elif failure == "missing":
        choices.pop()
    else:
        audit.pop()
    result = analyze.check(**staged_check).json()
    assert result["status"] == "unavailable" and not result["findings"]
    assert len(calls) == (2 if failure == "audit" else 1)


def test_no_inference_from_silence(analyze, staged_check, model_calls):
    calls, choices, _ = model_calls
    for item in choices:
        item["relation"] = "insufficient"
    result = analyze.check(**staged_check).json()
    assert result == dict(
        status="checked", findings=[], withheld=0, scope_excluded=0, missing_scope=[]
    )
    assert len(calls) == 1


def test_different_conditions_do_not_become_a_counterexample(analyze, staged_check, model_calls):
    _, choices, _ = model_calls
    choices[0]["relation"] = "different_conditions"
    result = analyze.check(**staged_check).json()
    assert [r["relation"] for r in result["findings"]] == ["different_conditions"]


@pytest.mark.parametrize(
    "claim",
    [
        "在 WikiSQL 和 MultiNLI 上，所有模型都使用相同的归一化。",
        "Models on SQuAD-v2 and GLUE have the same normalisation.",
    ],
)
def test_explicit_scope_cannot_be_borrowed(analyze, staged_check, model_calls, claim):
    calls, _, _ = model_calls
    result = analyze.check(**(staged_check | dict(hypothesis=claim))).json()
    assert len(result["missing_scope"]) == 2
    assert result["scope_excluded"] == 2 and not result["findings"]
    assert len(calls) == 1


def test_named_scope_requires_whole_token():
    names = hypothesis._named_scopes("在 WikiSQL 和 MultiNLI 上，效果相同。")
    assert names == {"WikiSQL", "MultiNLI"}
    assert hypothesis._covers_scope(names, "WikiSQL and MultiNLI.")
    assert not hypothesis._covers_scope(names, "WikiSQL and MultiNLI-v2.")


def test_related_search_uses_body_scope_and_keeps_newest_matching_version(analyze):
    ids = ["refs", "plan", "copy", "right", "other", "left", "up", "down"]
    rows = analyze.related(idea="LayerNorm", document_ids=ids).json()
    assert {row["source"]["document_id"] for row in rows} == {"left", "right"}
    assert {row["source"]["quote"] for row in rows} == {LEFT, RIGHT}
    assert all(row["terms"] == ["LayerNorm"] for row in rows)
    assert all(row["contrast_topic"] for row in rows)
    assert analyze.related(idea="LayerNorm", document_ids=["other", "refs"]).json() == []
    assert analyze.related(idea="  ", document_ids=ids).status_code == 422
    assert analyze.related(idea="LayerNorm", document_ids=["left", "unknown"]).status_code == 409
    assert analyze("LayerNorm", ids).status_code == 422


def test_related_rank_prefers_joint_mentions(analyze):
    rows = analyze.related(
        idea="LoRA 投影", document_ids=["partial", "other", "lora", "qlora"]
    ).json()
    assert [m["source"]["document_id"] for m in rows] == ["lora", "qlora", "partial"]
    assert analyze.related(idea="量子纠缠", document_ids=["left", "right"]).json() == []


def test_related_pair_stays_together_above_unpaired_mentions(analyze):
    ids = ["partial", "lora", "qlora"]
    rows = analyze.related(idea="LoRA", document_ids=ids).json()
    assert [m["source"]["document_id"] for m in rows] == ["lora", "qlora", "partial"]
    assert rows[0]["contrast_topic"] and rows[0]["contrast_topic"] == rows[1]["contrast_topic"]
    assert rows[-1]["contrast_topic"] is None
    conditioned = analyze.related(idea="LoRA 量化", document_ids=ids).json()
    assert not any(row["contrast_topic"] for row in conditioned)
