"""The member MCID signs in, as its token exchange describes them."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class McidMember:
    discord_id: str
    email: str | None
    name: str | None
    is_club_member: bool

    @classmethod
    def from_exchange(cls, data: dict[str, Any]) -> McidMember | None:
        """The member of POST /auth/token's answer, or None when it has none."""
        member = data.get("member")
        if not isinstance(member, dict):
            return None
        discord_id = str(member.get("id") or "").strip()
        if not discord_id:
            return None
        email = member.get("email")
        email = email.strip().lower() if isinstance(email, str) else ""
        # The name the club knows them by first, then Discord's.
        name = next(
            (
                str(value).strip()
                for value in (
                    member.get("preferredName"),
                    member.get("displayName"),
                    member.get("globalName"),
                    member.get("username"),
                )
                if value and str(value).strip()
            ),
            None,
        )
        return cls(
            discord_id=discord_id,
            email=email or None,
            name=name,
            is_club_member=member.get("isClubMember") is True,
        )
