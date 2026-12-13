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
from app.models.chunk import DocumentChunk
from app.models.document import Document
from app.schemas.agent import EvidenceAnchor
from app.services import dispute_discovery, evidence_review
from app.services.research_feasibility import _concepts, _hits

LEFT = "We employ a residual connection followed by layer normalization."
RIGHT = "Pre-LN places the layer normalization inside the residual branch."
GOAL = "We plan to investigate layer normalization under different learning rates."


@pytest.fixture
def analyze(tmp_path, monkeypatch):
    def no_provider():
        pytest.fail("local analysis must not use a model provider")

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
