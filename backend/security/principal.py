"""Principal assignment vocabulary shared by auth and authorization."""

from __future__ import annotations

PENDING_PRINCIPAL_TIER = -1
ASSIGNED_PRINCIPAL_TIERS = {0, 1, 2}


def is_assigned_principal_tier(tier_level: int | None) -> bool:
    return tier_level in ASSIGNED_PRINCIPAL_TIERS
