"""pgvector literal formatting for embeddings."""

from app.core.vector import vector_literal


def test_rounds_to_six_decimals() -> None:
    assert vector_literal([0.123456789]) == "[0.123457]"


def test_keeps_short_values_readable() -> None:
    assert vector_literal([0.1, -0.2, 1.0]) == "[0.1, -0.2, 1.0]"


def test_rejects_non_finite_values() -> None:
    import pytest

    for bad in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError):
            vector_literal([0.1, bad])


def test_rejects_values_that_overflow_float32() -> None:
    import pytest

    with pytest.raises(ValueError):
        vector_literal([1e39])


def test_is_much_smaller_than_the_full_repr() -> None:
    import math

    # Real embeddings are float32 widened to float64, so str() prints long
    # values; sin() has the same shape of representation.
    embedding = [math.sin(i) for i in range(512)]
    full = "[" + ", ".join(str(x) for x in embedding) + "]"
    assert len(vector_literal(embedding)) < len(full) * 0.75
