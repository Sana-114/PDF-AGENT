import pytest
from pydantic import ValidationError

from app.schemas.agent import EvidenceAnchor
from app.services.metric_review import ReviewRequest, parameter_targets, review


def test_parameter_queries_normalize_units_and_ignore_unqualified_numbers():
    assert parameter_targets("37B、37 billion、1.50 million，表 2，28.4 BLEU") == [
        ("37", "B"),
        ("1.5", "M"),
    ]


def anchor(doc, text, kind="text"):
    return EvidenceAnchor(
        document_id=doc, evidence_id="E1", page_number=2, quote=text, score=1, source_type=kind
    )


class Search:
    def __init__(self, first, extra=None):
        self.first = first
        self.extra = extra or {}
        self.calls = []

    def search(self, query, document_ids, top_k):
        (doc,) = document_ids
        repeated = doc in self.calls
        self.calls.append(doc)
        return (self.extra if repeated else self.first).get(doc, [])


def check(metric, search):
    return review(
        ReviewRequest(metric=metric, document_ids=("a", "b")), {"a": "A", "b": "B"}, search
    )


def test_table_columns_and_followup_keep_source():
    table = "| Model | BLEU | | Cost |\n| | EN-DE | EN-FR | EN-DE |\n| Large | 28.4 | 41.0 | 99 |"
    search = Search(
        {"b": [anchor("b", "Our model achieves 34.1 BLEU on English-to-German.")]},
        {"a": [anchor("a", table, "table"), anchor("elsewhere", "We report 77 BLEU.")]},
    )
    result = check("bleu", search)
    assert [row.value for row in result.groups[0]] == ["28.4", "41.0"]
    assert result.supplemented == [True, True]
    assert [row[0].status for row in result.verdicts] == ["insufficient", "conflict"]
    assert result.groups[0][0].source.quote == table


def test_counts_mixed_regimes_and_missing():
    result = check(
        "parameters",
        Search(
            {
                "a": [
                    anchor(
                        "a",
                        "The model with 671B total parameters with 37B activated for each token.",
                    )
                ],
                "b": [anchor("b", "A model with 175 billion parameters. Also 8B parameters.")],
            }
        ),
    )
    assert [[s.status for s in row] for row in result.verdicts] == [
        ["comparable", "insufficient"],
        ["conflict", "insufficient"],
    ]


def test_score_protocol_required_and_mismatch_blocks():
    signature = "nrefs:1|case:mixed|eff:no|tok:13a|smooth:exp|version:2.4.0"
    a = f"On newstest2014 EN-DE ({signature}) we achieved 28.4 BLEU."
    for b, expected in [
        (a, "comparable"),
        (a.replace("13a", "intl"), "conflict"),
        (a.replace(signature, ""), "insufficient"),
    ]:
        result = check("bleu", Search({"a": [anchor("a", a)], "b": [anchor("b", b)]}))
        assert result.verdicts[0][0].status == expected


def test_gains_and_references_do_not_supply_scores():
    result = check(
        "bleu",
        Search(
            {
                "a": [
                    anchor("a", "The model improves by 2 BLEU."),
                    anchor("a", "We achieve 28.4 BLEU.", "reference"),
                ]
            }
        ),
    )
    assert result.groups == [[], []]
    with pytest.raises(ValidationError):
        ReviewRequest(metric="bleu", document_ids=("a", "a"))


def test_followup_requires_explicit_link_to_table():
    table = anchor("a", "Table 3\n| Model | BLEU |\n| | EN-DE |\n| Big | 31 |", "table")
    sig = "nrefs:1|case:mixed|eff:no|tok:13a|smooth:exp|version:2.4.0"
    prose = anchor("b", f"On EN-DE newstest2014 ({sig}) we report 30 BLEU.")
    for number, expected in [(3, "comparable"), (4, "insufficient")]:
        footnote = anchor("a", f"All BLEU scores in Table {number} use newstest2014 ({sig}).")
        result = check("bleu", Search({"a": [table], "b": [prose]}, {"a": [footnote]}))
        assert result.verdicts[0][0].status == expected
        assert bool(result.groups[0][0].condition_sources) == (number == 3)


def test_different_scale_units_and_ambiguous_scopes():
    results = check(
        "parameters",
        Search(
            {
                "a": [
                    anchor(
                        "a",
                        "A model with 700 million parameters. "
                        "A model with 1 billion parameters per expert.",
                    )
                ],
                "b": [anchor("b", "A model with 1 billion parameters.")],
            }
        ),
    )
    assert "后者数值较高" in results.verdicts[0][0].wording
    assert results.verdicts[1][0].status == "insufficient"
