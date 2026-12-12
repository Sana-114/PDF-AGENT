"""Exercise the same question through comparison, chat and saved turns."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.routes.agent import router
from app.core.database import Base, get_db
from app.models.document import Document
from app.schemas.agent import EvidenceAnchor
from app.services.automatic_comparison import comparison_metric


@pytest.fixture
def client(monkeypatch):
    quotes = {
        "a": "Introduction. A model with 175 billion parameters. We achieved 28.4 BLEU on EN-DE.",
        "b": "A model with 671B total parameters with 37B activated for each token. "
        "We achieved 28.4 BLEU on EN-DE. We achieved 41.8 BLEU on EN-FR. "
        "We train a baseline MoE model comprising 15.7B total parameters.",
        "c": "A model with 2B total parameters. A model with 3B total parameters.",
    }

    class Retriever:
        def __init__(self, db):
            self.db = db

        def search(self, question, document_ids, top_k):
            (doc,) = document_ids
            return [
                EvidenceAnchor(
                    document_id=doc, evidence_id="E1", page_number=2, score=1, quote=quotes[doc]
                )
            ]

    monkeypatch.setattr("app.services.automatic_comparison.HybridRetriever", Retriever)
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        for doc in quotes:
            db.add(
                Document(
                    id=doc,
                    original_filename=doc + ".pdf",
                    status="ready",
                    title=doc,
                    storage_key=doc,
                    sha256=doc,
                    size_bytes=1,
                )
            )
        db.commit()

    def session():
        with Session(engine) as db:
            yield db

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = session
    with TestClient(app) as api:
        yield api
    engine.dispose()


@pytest.mark.parametrize("route", ["/ask", "/compare"])
def test_explicit_pair_rejects_cross_scope_and_keeps_both_anchors(client, route):
    response = client.post(
        route, json={"document_ids": ["b", "a"], "question": "比较1750亿和370亿参数"}
    )
    response.raise_for_status()
    data = response.json()
    assert data["provider"] == "metric_review"
    first, second, conditions = data["trace"]
    assert [first["skill"], second["skill"]] == [
        "search_evidence", "search_evidence"
    ]
    assert "《b》" in first["summary"] and "《a》" in second["summary"]
    assert "词法检索" in first["summary"] and "重排" not in first["summary"]
    assert conditions["status"] == "conflict"
    assert "参数口径不同" in conditions["summary"]
    assert "不能直接排名" in data["answer"]
    assert "激活参数 37B" in data["answer"]
    assert "数值较高" not in data["answer"]
    assert data["claims"][0]["evidence_ids"] == ["E1", "E2"]
    assert [e["document_id"] for e in data["evidence"]] == ["b", "a"]
    assert all(e["page_number"] == 2 for e in data["evidence"])
    assert data["evidence"][1]["quote"].startswith("A model")


def test_followup_uses_current_question_and_preserves_sources(client):
    conversation = client.post("/conversations", json={"document_ids": ["a", "b"]}).json()
    path = "/conversations/" + conversation["id"]
    for question in ["比较两篇论文的参数量，哪个更大？", "比较28.4和41.8 BLEU"]:
        client.post(path + "/messages", json={"question": question}).raise_for_status()
    messages = client.get(path).json()["messages"]
    assert "总参数 671B" in messages[1]["content"]
    assert "激活参数 37B" in messages[1]["content"]
    assert "后者数值较高" in messages[1]["content"]
    assert "翻译方向不同" in messages[3]["content"]
    assert "总参数" not in messages[3]["content"]
    assert len(messages[3]["evidence"]) == 2
    assert "翻译方向不同" in messages[3]["trace"][-1]["summary"]
    assert "参数口径" not in messages[3]["trace"][-1]["summary"]


@pytest.mark.parametrize(
    ("docs", "question"),
    [
        (["a", "b"], "比较175B和999B的参数量"),
        (["a", "b"], "比较28.4 BLEU 和 28.4 BLEU"),
        (["a", "c"], "比较两篇论文的参数量，哪个更大？"),
    ],
)
def test_no_ranking_when_requested_values_or_protocol_are_unclear(client, docs, question):
    result = client.post("/compare", json={"document_ids": docs, "question": question}).json()
    assert result["insufficient_evidence"]
    assert result["trace"][-1]["status"] == "insufficient"
    assert "数值较高" not in result["answer"]
    assert "数值相同" not in result["answer"]


@pytest.mark.parametrize(
    "question",
    [
        "对比参数量和上下文窗口",
        "比较两种方法的架构",
        "比较1B和2B tokens",
        "为什么两个模型参数量差距大？",
        "对比超参数学习率设置",
    ],
)
def test_general_agent_keeps_other_questions(question):
    assert comparison_metric(question) is None


def test_explicit_baseline_remains_searchable(client):
    result = client.post(
        "/compare", json={"document_ids": ["a", "b"], "question": "比较175B和15.7B基线模型参数量"}
    ).json()
    assert "15.7B" in result["answer"]
    assert "671B" not in result["answer"]
    assert "baseline" in result["evidence"][1]["quote"]
