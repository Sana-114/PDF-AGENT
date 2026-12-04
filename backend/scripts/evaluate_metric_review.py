"""Run paired comparisons on official PDF records in an isolated SQLite index."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import fitz
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.routes.agent import router
from app.core.config import settings
from app.core.database import Base, get_db
from app.models.chunk import DocumentChunk
from app.models.document import Document

# Physical page 1, labels transcribed from the named primary PDFs before evaluation.
GPT = "2005.14165v4"
GLM = "2210.02414v2"
DS = "2412.19437v1"
LLAMA = "2407.21783v3"
V1 = "1706.03762v1"
V7 = "1706.03762v7"
CASES = [
    ("parameters", GPT, "175B", GLM, "130B", "comparable"),
    ("parameters", DS, "671B", GPT, "175B", "comparable"),
    ("parameters", DS, "37B", GPT, "175B", "conflict"),
    ("parameters", DS, "37B", LLAMA, "405B", "conflict"),
    ("parameters", DS, "671B", LLAMA, "405B", "conflict"),
    ("bleu", V1, "28.4", V7, "41.8", "conflict"),
    ("bleu", V7, "28.4", V1, "41.0", "conflict"),
    ("bleu", V1, "28.4", V7, "28.4", "insufficient"),
    ("bleu", V1, "41.0", V7, "41.8", "insufficient"),
]


def evaluate(folder, full_text=False):
    cases = [(*case, 1, 1) for case in CASES]
    if full_text:
        # Additional annotations from body pages of two other PDFs.
        cases.extend(
            [
                ("parameters", "1910.02054v3", "17B", "2406.14491v2", "7B", "comparable", 5, 4),
                ("parameters", "1910.02054v3", "17B", DS, "37B", "conflict", 5, 1),
            ]
        )
    with TemporaryDirectory() as tmp:
        engine = create_engine("sqlite:///" + (Path(tmp) / "test.db").as_posix())
        try:
            Base.metadata.create_all(engine)
            with Session(engine) as db:
                for name in sorted({x[i] for x in cases for i in (1, 3)}):
                    path = folder / (name + ".pdf")
                    db.add(
                        Document(
                            id=name,
                            original_filename=path.name,
                            status="ready",
                            title=name,
                            storage_key=name,
                            sha256=sha256(path.read_bytes()).hexdigest(),
                            size_bytes=path.stat().st_size,
                        )
                    )
                    db.flush()
                    with fitz.open(path) as pdf:
                        chunk_index = 0
                        for page in pdf:
                            if page.number and not full_text:
                                break
                            for i, block in enumerate(page.get_text("blocks")):
                                quote = block[4].strip()
                                db.add(
                                    DocumentChunk(
                                        document_id=name,
                                        chunk_index=chunk_index,
                                        page_number=page.number + 1,
                                        section=f"Page {page.number + 1}",
                                        block_ids_json=json.dumps([f"p{page.number + 1}-b{i}"]),
                                        bbox_json=json.dumps(block[:4]),
                                        text=quote,
                                        char_count=len(quote),
                                    )
                                )
                                chunk_index += 1
                db.commit()

            def isolated_session():
                with Session(engine) as db:
                    yield db

            app = FastAPI()
            app.include_router(router)
            app.dependency_overrides[get_db] = isolated_session
            rows = []
            with TestClient(app) as client:
                for metric, a, va, b, vb, expected, pa, pb in cases:
                    # Specify which of two published 405B records was selected.
                    note = "可训练参数" if b == LLAMA else ""
                    question = (
                        f"原文中 {va} 与 {vb} {note} 的{metric}能否直接比较？"
                        "核对数值口径、任务和评分条件。"
                    )
                    base = dict(question=question, document_ids=[a, b])
                    baseline = {}
                    if not full_text:
                        old = client.post("/compare", json=base)
                        old.raise_for_status()
                        baseline = old.json()
                    response = client.post("/compare/conditions", json={**base, "metric": metric})
                    response.raise_for_status()
                    data = response.json()
                    indices = [
                        next(
                            (
                                j
                                for j, obs in enumerate(group)
                                if obs["value"] == value
                                and obs["source"]["page_number"] == page_number
                                and (not scope or scope in obs["conditions"].values())
                            ),
                            None,
                        )
                        for group, value, scope, page_number in zip(
                            data["groups"], (va, vb), ("", note), (pa, pb), strict=True
                        )
                    ]
                    finding = None if None in indices else data["verdicts"][indices[0]][indices[1]]
                    rows.append(
                        {
                            "question": question,
                            "documents": [a, b],
                            "expected_pages": [pa, pb],
                            "expected": expected,
                            "actual": finding and finding["status"],
                            "finding": finding,
                            "candidate_indices": indices,
                            "baseline_provider": baseline.get("provider"),
                            "baseline_answer": baseline.get("answer"),
                        }
                    )
            return rows
        finally:
            engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf_dir", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument(
        "--generated-baseline",
        action="store_true",
        help="Use the configured LLM for the baseline on the public first-page excerpts",
    )
    parser.add_argument(
        "--full-text",
        action="store_true",
        help="Search all pages for the annotated measurements using the conditions endpoint",
    )
    args = parser.parse_args()
    if args.full_text and args.generated_baseline:
        parser.error("Select one evaluation mode")
    settings.vector_search_enabled = False
    if not args.generated_baseline:
        settings.llm_provider = "extractive"
    settings.reranker_provider = "disabled"
    rows = evaluate(args.pdf_dir, full_text=args.full_text)
    args.report.parent.mkdir(exist_ok=True, parents=True)
    args.report.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in rows:
        print(r["documents"], r["expected"], r["actual"])
    raise SystemExit(any(r["expected"] != r["actual"] for r in rows))
