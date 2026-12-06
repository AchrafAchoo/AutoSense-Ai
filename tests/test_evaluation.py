import pytest

from src.evaluation import (
    EvaluationCase,
    evaluate_retrieval,
    mean_reciprocal_rank,
    ndcg_at_k,
    recall_at_k,
)


def test_metrics_on_small_synthetic_ranking() -> None:
    ranked = ["irrelevant", "relevant-a", "relevant-b"]
    relevant = frozenset({"relevant-a", "relevant-b"})

    assert recall_at_k(ranked, relevant, 2) == pytest.approx(0.5)
    assert mean_reciprocal_rank(ranked, relevant) == pytest.approx(0.5)
    assert ndcg_at_k(ranked, relevant, 2) == pytest.approx(
        (1 / 1.584962500721156) / (1 + 1 / 1.584962500721156)
    )


def test_evaluate_retrieval_averages_metrics_across_cases() -> None:
    metrics = evaluate_retrieval(
        [
            EvaluationCase(["a", "x"], frozenset({"a"})),
            EvaluationCase(["x", "b"], frozenset({"b"})),
        ],
        k=1,
    )

    assert metrics.recall_at_k == pytest.approx(0.5)
    assert metrics.mrr == pytest.approx(0.75)
    assert metrics.ndcg_at_k == pytest.approx(0.5)


@pytest.mark.parametrize("k", [0, -1])
def test_metrics_require_positive_k(k: int) -> None:
    with pytest.raises(ValueError, match="positif"):
        recall_at_k(["a"], frozenset({"a"}), k)


def test_evaluation_requires_cases_and_relevant_items() -> None:
    with pytest.raises(ValueError, match="Au moins"):
        evaluate_retrieval([], k=1)
    with pytest.raises(ValueError, match="pertinent"):
        mean_reciprocal_rank(["a"], frozenset())
