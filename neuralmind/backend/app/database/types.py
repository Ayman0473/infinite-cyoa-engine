"""Cross-database custom SQLAlchemy column types (pgvector + SQLite fallback)."""

import json
from typing import Any, List, Optional

from sqlalchemy import Text
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator

try:
    from pgvector.sqlalchemy import Vector as PgVector  # type: ignore[import-not-found]
except ImportError:
    PgVector = None


class VectorType(TypeDecorator[Optional[List[float]]]):
    """Store dense embedding vectors in pgvector on PostgreSQL and JSON text elsewhere."""

    impl = Text
    cache_ok = True

    def __init__(self, dimension: int = 384) -> None:
        super().__init__()
        self.dimension = dimension

    def load_dialect_impl(self, dialect: Dialect) -> Any:
        if dialect.name == "postgresql" and PgVector is not None:
            return dialect.type_descriptor(PgVector(self.dimension))
        return dialect.type_descriptor(Text())

    def process_bind_param(
        self, value: Optional[List[float]], dialect: Dialect
    ) -> Any:
        if value is None:
            return None
        if dialect.name == "postgresql" and PgVector is not None:
            return [float(x) for x in value]
        return json.dumps([float(x) for x in value])

    def process_result_value(
        self, value: Any, dialect: Dialect
    ) -> Optional[List[float]]:
        if value is None:
            return None
        if isinstance(value, list):
            return [float(x) for x in value]
        if isinstance(value, str):
            return [float(x) for x in json.loads(value)]
        return [float(x) for x in value]
