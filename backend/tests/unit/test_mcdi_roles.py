"""Which MCDI (Discord) roles open the staff dashboard, and as what."""

import pytest

from app.service.mcdi_roles import resolve_staff_role
from db.generated.models import StaffRole


def roles(*names: str) -> dict:
    return {"roles": [{"roleName": name} for name in names]}


@pytest.mark.parametrize("name", ["Dev Leads", "Dev manager", "DevProjectManager", "dev leads"])
def test_dev_leads_are_admins(name: str) -> None:
    assert resolve_staff_role(roles(name)) == StaffRole.ADMIN


@pytest.mark.parametrize(
    "name",
    ["Development", "Web Development", "Mobile Development", "MC Website Dev"],
)
def test_a_plain_dev_role_gives_no_access(name: str) -> None:
    assert resolve_staff_role(roles(name)) is None


def test_a_dev_who_is_also_in_multimedia_gets_the_multimedia_role() -> None:
    assert resolve_staff_role(roles("Development", "Multimedia")) == StaffRole.MULTI
