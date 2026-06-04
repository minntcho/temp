"""Company-owned row visibility helpers.

Temporary company visibility v1: tier-0 principals can see every company-owned
row; assigned non-tier-0 principals are scoped to their own company.
The role and multi-tier object-scope scenarios are not modeled yet.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Query

from database.models import User


def can_view_all_company_rows_v1(current_user: User) -> bool:
    """Return whether the current temporary visibility model allows all companies."""

    company = getattr(current_user, "company", None)
    return getattr(company, "tier_level", None) == 0


def scope_company_owned_query_v1(
    query: Query,
    current_user: User,
    owner_company_id_column: Any,
) -> Query:
    """Apply the temporary company-owned data visibility scope to a SQLAlchemy query."""

    if can_view_all_company_rows_v1(current_user):
        return query
    return query.filter(owner_company_id_column == current_user.company_id)
