from __future__ import annotations

from collections.abc import Callable
from uuid import uuid4

from sqlalchemy.orm import Session


RUNTIME_ID_SUFFIX_HEX_LENGTH = 16
RUNTIME_ID_MAX_LENGTH = 32
DEFAULT_MAX_RUNTIME_ID_ATTEMPTS = 16


def generate_prefixed_runtime_id(
    prefix: str,
    *,
    token_factory: Callable[[], str] | None = None,
) -> str:
    token = (token_factory or _uuid_hex)()
    suffix = token.lower()[:RUNTIME_ID_SUFFIX_HEX_LENGTH]
    runtime_id = f"{prefix}-{suffix}"
    if len(runtime_id) > RUNTIME_ID_MAX_LENGTH:
        raise ValueError(f"runtime id prefix is too long: {prefix}")
    return runtime_id


def generate_unique_runtime_id(
    db: Session,
    entity: type,
    id_attribute: str,
    prefix: str,
    *,
    token_factory: Callable[[], str] | None = None,
    max_attempts: int = DEFAULT_MAX_RUNTIME_ID_ATTEMPTS,
) -> str:
    column = getattr(entity, id_attribute)
    for _attempt in range(max_attempts):
        candidate = generate_prefixed_runtime_id(prefix, token_factory=token_factory)
        if db.query(entity).filter(column == candidate).first() is None:
            return candidate
    raise RuntimeError(f"could not generate unique runtime id for prefix {prefix}")


def _uuid_hex() -> str:
    return uuid4().hex
