from __future__ import annotations

import re

import pytest
from sqlalchemy import Column, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from services.runtime_id_generation import (
    RUNTIME_ID_MAX_LENGTH,
    generate_prefixed_runtime_id,
    generate_unique_runtime_id,
)


Base = declarative_base()


class RuntimeRow(Base):
    __tablename__ = "runtime_rows"

    row_id = Column(String(32), primary_key=True)


def test_generate_prefixed_runtime_id_keeps_prefix_and_uses_bounded_hex_suffix():
    generated = generate_prefixed_runtime_id("AE", token_factory=lambda: "abcdef0123456789fedcba")

    assert generated == "AE-abcdef0123456789"
    assert len(generated) <= RUNTIME_ID_MAX_LENGTH
    assert re.fullmatch(r"AE-[0-9a-f]{16}", generated)


def test_generate_unique_runtime_id_skips_existing_collision_before_returning_candidate():
    session = make_session()
    session.add(RuntimeRow(row_id="REV-aaaaaaaaaaaaaaaa"))
    session.commit()
    tokens = iter(["aaaaaaaaaaaaaaaa0000", "bbbbbbbbbbbbbbbb0000"])

    generated = generate_unique_runtime_id(
        session,
        RuntimeRow,
        "row_id",
        "REV",
        token_factory=lambda: next(tokens),
    )

    assert generated == "REV-bbbbbbbbbbbbbbbb"


def test_generate_unique_runtime_id_fails_closed_after_repeated_collisions():
    session = make_session()
    session.add(RuntimeRow(row_id="RQ-cccccccccccccccc"))
    session.commit()

    with pytest.raises(RuntimeError, match="unique runtime id"):
        generate_unique_runtime_id(
            session,
            RuntimeRow,
            "row_id",
            "RQ",
            token_factory=lambda: "cccccccccccccccc0000",
            max_attempts=2,
        )


def make_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()
