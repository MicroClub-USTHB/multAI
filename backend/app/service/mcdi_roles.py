from typing import Any

from app.core.config import settings
from db.generated.models import StaffRole


def resolve_staff_role(mcdi_data: dict[str, Any]) -> StaffRole | None:
    """Map MCDI (Discord) roles to a staff role. None means no dashboard access."""
    names = {
        str(r.get("roleName", "")).strip().lower()
        for r in (mcdi_data.get("roles") or [])
        if isinstance(r, dict)
    }

    def has(candidates: list[str]) -> bool:
        return any(c.strip().lower() in names for c in candidates)

    if has(settings.MCDI_ADMIN_ROLES):
        return StaffRole.ADMIN
    if has(settings.MCDI_TEAM_LEAD_ROLES):
        return StaffRole.MULTI_TEAM_LEAD
    if has(settings.MCDI_MULTI_ROLES):
        return StaffRole.MULTI
    return None


# Reserved top-level domain (RFC 2606): such an address can never receive mail.
NO_EMAIL_DOMAIN = "mcid.invalid"


def resolve_staff_identity(mcdi_data: dict[str, Any]) -> str | None:
    """The key a staff member is stored under: their MCID email, lowercased.

    MCID's email is optional (Discord does not always share one). Without it,
    the member's MCID id, which is stable, stands in as a placeholder address.
    None when MCID gave neither."""
    member = mcdi_data.get("member") or {}
    email = member.get("email")
    if isinstance(email, str) and email.strip():
        return email.strip().lower()
    member_id = str(member.get("id") or "").strip()
    if member_id:
        return f"mcid-{member_id}@{NO_EMAIL_DOMAIN}"
    return None
