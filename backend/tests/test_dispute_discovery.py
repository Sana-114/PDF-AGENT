import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.routes.agent import router
from app.core.database import Base, get_db
from app.llm.base import LLMResponseError
from app.llm.disputes import ProposedFinding
from app.models.chunk import DocumentChunk
from app.models.document import Document
from app.services import dispute_discovery as discovery


@pytest.fixture
def scan():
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
    with TestClient(app) as client:

        def run(left, right, semantic=False, versions=False, section=None):
            with Session(engine) as db:
                for i, text in enumerate([left, right], 1):
                    key = str(i)
                    db.add(
                        Document(
                            id=key,
                            title="Paper " + key,
                            storage_key=key,
                            size_bytes=100,
                            original_filename=key + ".pdf",
                            sha256=key,
                            status="ready",
                            arxiv_id="1234.56789v" + key if versions else None,
                        )
                    )
                    db.flush()
                    db.add(
                        DocumentChunk(
                            document_id=key,
                            chunk_index=0,
                            page_number=i,
                            text=text,
                            section=section,
                            char_count=len(text),
                            block_ids_json=json.dumps([key]),
                            bbox_json="[10,20,50,90]",
                        )
                    )
                db.commit()
            response = client.post(
                "/compare/disputes", json={"document_ids": ["1", "2"], "semantic": semantic}
            )
            response.raise_for_status()
            return response.json()

        yield run, client
    engine.dispose()


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [
        ("Dropout improves accuracy on SQuAD.", "Dropout reduces accuracy on SQuAD.", "direction"),
        ("Alpha outperforms Beta on X.", "Beta outperforms Alpha on X.", "direction"),
        ("Dropout在测试集上提高了准确率。", "Dropout在测试集上降低了准确率。", "direction"),
        ("Dropout improves accuracy on X.", "Dropout reduces accuracy on Y.", "conditions"),
        ("Dropout improves accuracy.", "Dropout does not improve accuracy.", "conditions"),
        ("Dropout improves accuracy.", "Dropout improves accuracy.", None),
        ("Dropout does not improve accuracy.", "Dropout reduces accuracy.", None),
        ("Dropout improves accuracy.", "Dropout reduces latency.", None),
        ("Dropout improves accuracy.", "Quantization reduces accuracy.", None),
        ("Dropout improves accuracy.", "Dropout might reduce accuracy.", None),
        ("Dropout improves accuracy.", "Dropout does not reduce accuracy.", None),
        ("Our method improves accuracy.", "Our method reduces accuracy.", None),
        ("Dropout improves accuracy.", "No relevant measurement.", None),
    ],
)
def test_screening_requires_independent_evidence(scan, monkeypatch, left, right, expected):
    monkeypatch.setattr(discovery, "get_llm_provider", lambda: pytest.fail("local only"))
    run, _ = scan
    data = run(left, right)
    assert data["semantic_status"] == "off"
    if expected is None:
        assert not data["findings"]
        return
    (finding,) = data["findings"]
    assert finding["kind"] == expected
    for i, side in enumerate(finding["sides"], 1):
        source = side["source"]
        assert source["document_id"] == str(i) and source["page_number"] == i
        assert source["quote"] == [left, right][i - 1]
        assert source["bbox"] == [10, 20, 50, 90]
        assert source["block_ids"] == [str(i)]


@pytest.mark.parametrize("versions", [False, True])
def test_ignore_bibliography_and_versions(scan, versions):
    run, _ = scan
    data = run(
        "Dropout improves accuracy.",
        "Dropout reduces accuracy.",
        versions=versions,
        section=None if versions else "References",
    )
    assert not data["findings"]
    assert data["skipped_pairs"] == int(versions)


def test_validate_scope(scan):
    _, client = scan
    for ids, status in [(["1", "1"], 422), (["1", "2"], 409), (list("1234567"), 422)]:
        assert client.post("/compare/disputes", json={"document_ids": ids}).status_code == status


@pytest.mark.parametrize("case", ["ok", "invalid", "same", "uncertain", "failed"])
def test_semantic_requires_two_attributed_quotes_and_all_three_verdicts(scan, monkeypatch, case):
    run, _ = scan
    left = "We propose to fine-tune each task using a small auxiliary output layer."
    right = "We use text examples without any gradient updates to specify a task."

    class Provider:
        async def propose_disputes(self, payload):
            assert payload["passages"] == [
                {"id": "E1", "paper": "P1", "text": left},
                {"id": "E2", "paper": "P2", "text": right},
            ]
            return [
                ProposedFinding(
                    kind="method",
                    topic="任务适配",
                    left=dict(id="E1", position="微调输出层", excerpt=left),
                    right=dict(
                        id="E1" if case == "same" else "E2",
                        position="不用梯度",
                        excerpt=left
                        if case == "same"
                        else right + ("!" if case == "invalid" else ""),
                    ),
                )
            ]

        async def review_claims(self, claims, evidence):
            assert case not in {"invalid", "same"}
            assert [c.evidence_ids for c in claims] == [["E1"], ["E2"], ["E1", "E2"]]
            assert all(e.document_title is None and e.chunk_id is None for e in evidence)
            if case == "failed":
                raise LLMResponseError("service unavailable")
            return [
                dict(
                    claim_index=i,
                    reason="review",
                    status=("uncertain" if i == 2 and case == "uncertain" else "supported"),
                )
                for i in [2, 0, 1]
            ]

    monkeypatch.setattr(discovery, "get_llm_provider", Provider)
    data = run(left, right, semantic=True)
    assert data["semantic_status"] == ("unavailable" if case == "failed" else "checked")
    assert data["filtered_count"] == int(case in {"invalid", "same", "uncertain"})
    assert len(data["findings"]) == int(case == "ok")
    if case == "ok":
        assert data["findings"][0]["origin"] == "semantic"


def test_no_provider_still_keeps_local_findings(scan, monkeypatch):
    monkeypatch.setattr(discovery, "get_llm_provider", object)
    run, _ = scan
    result = run(
        "We show that Dropout improves accuracy on SQuAD.",
        "We show that Dropout reduces accuracy on SQuAD.",
        semantic=True,
    )
    assert result["semantic_status"] == "unavailable"
    assert result["findings"][0]["kind"] == "direction"


@pytest.mark.parametrize(
    ("left", "right", "kind"),
    [
        ("Dropout improves loss.", "Dropout reduces loss.", None),
        (
            "We employ a residual connection, followed by layer normalization.",
            "The Pre-LN model puts layer normalization inside the residual connection.",
            "method",
        ),
        (
            "We employ a residual connection, followed by layer normalization.",
            "We do not think the Pre-LN model puts layer normalization inside the residual.",
            None,
        ),
        (
            "We use LoRA. Adapting both Wq and Wv yields the best performance.",
            "LoRA on query and value projections cannot match full finetuning performance.",
            "conditions",
        ),
        (
            "Adapting both Wq and Wv yields the best performance.",
            "LoRA on query and value projections cannot match full finetuning performance.",
            None,
        ),
    ],
)
def test_scope_and_design_guards(scan, left, right, kind):
    run, _ = scan
    rows = run(left, right)["findings"]
    assert [row["kind"] for row in rows] == ([kind] if kind else [])
    if kind:
        assert rows[0]["sides"][0]["source"]["quote"] == left
