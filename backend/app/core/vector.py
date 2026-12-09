"""pgvector text literals from face embeddings.

An embedding arrives as a list of Python floats (often widened to float64 from
the model's float32). `str()` on those prints ~19 characters per value, but
pgvector stores float32 anyway, so the extra digits are noise: they make every
SQL statement and network round trip about twice as big for no accuracy gain.
Six decimals keeps the rounding error far below the distance between two faces.
"""

from __future__ import annotations

import math
from collections.abc import Iterable

EMBEDDING_PRECISION = 6
_FLOAT32_MAX = 3.4028235e38


def vector_literal(
    embedding: Iterable[float], *, precision: int = EMBEDDING_PRECISION
) -> str:
    """`[0.1, -0.2]`-style literal, rounded and without trailing zeros.

    Six decimals keeps the rounding error negligible next to the distance
    between two different faces, while dropping the float64 digits that
    pgvector discards anyway (it stores float32).
    """
    values: list[str] = []
    for value in embedding:
        number = float(value)
        # pgvector stores float32: a finite float64 like 1e39 still becomes inf.
        if not math.isfinite(number) or abs(number) > _FLOAT32_MAX:
            raise ValueError("embedding contains a non-finite or too large value")
        values.append(repr(round(number, precision)))
    return "[" + ", ".join(values) + "]"
