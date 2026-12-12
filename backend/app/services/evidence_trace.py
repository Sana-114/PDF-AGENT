"""Report observed retrieval outcomes, never inferred model activity."""

from collections import Counter
from collections.abc import Iterable

from app.schemas.agent import EvidenceAnchor


def retrieval_summary(anchors: Iterable[EvidenceAnchor]) -> str:
    """Describe returned hits, not the size of the internal ranking pool."""
    modes: Counter[str] = Counter()
    reranked = 0
    for item in anchors:
        if item.retrieval_mode == "local_context":
            modes["local_context"] += 1
            continue
        modes[item.recall_mode or item.retrieval_mode] += 1
        reranked += item.retrieval_mode == "reranked"
    labels = {
        "hybrid": "词法与向量混合检索",
        "vector": "向量检索",
        "lexical": "词法检索",
        "reranked": "未记录初检方式",
        "local_context": "本地原文补查",
    }
    parts = [f"{label} {modes[key]} 条" for key, label in labels.items() if modes[key]]
    if not parts:
        return "未找到候选原文。"
    summary = "、".join(parts) + "。"
    if reranked:
        summary += f"其中 {reranked} 条经过重排。"
    return summary
