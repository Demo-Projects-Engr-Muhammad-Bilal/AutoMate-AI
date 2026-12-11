"""Portable embedding column.

On PostgreSQL the column is pgvector's `vector(768)` (see the migration). Vectors are
always written and compared with explicit `CAST(:param AS vector)` SQL in
`app/services/knowledge.py`, so behaviour does not depend on how a driver types string
parameters. On SQLite (offline tests) the column holds JSON text.
"""

import json

from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator


def to_vector_literal(values: list[float]) -> str:
    return "[" + ",".join(f"{float(v):.7g}" for v in values) + "]"


def parse_vector(value: str | list | None) -> list[float] | None:
    if value is None:
        return None
    if isinstance(value, list):
        return [float(v) for v in value]
    return [float(v) for v in json.loads(value)]


class EmbeddingVector(TypeDecorator):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return to_vector_literal(value)  # "[0.1,0.2]" is valid JSON and valid pgvector text

    def process_result_value(self, value, dialect):
        return parse_vector(value)
