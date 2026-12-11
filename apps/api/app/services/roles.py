"""Admin roles. owner > admin > agent."""

ROLES = ("agent", "admin", "owner")
_RANK = {role: index for index, role in enumerate(ROLES)}


def at_least(role: str, minimum: str) -> bool:
    return _RANK.get(role, -1) >= _RANK[minimum]
