"""add_photo_removal_requests

Revision ID: e5a2b9d3f7c8
Revises: d4f1a8c2e6b7
Create Date: 2026-12-14 10:00:00.000000

"""

from typing import Sequence, Union

from migrations.helper import run_sql_down, run_sql_up


# revision identifiers, used by Alembic.
revision: str = "e5a2b9d3f7c8"
down_revision: Union[str, Sequence[str], None] = "d4f1a8c2e6b7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    run_sql_up("add_photo_removal_requests")


def downgrade() -> None:
    run_sql_down("add_photo_removal_requests")
