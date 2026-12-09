"""add_photo_approval_uniqueness

Revision ID: b7d2e4f1a9c3
Revises: b7e1c2d3a404
Create Date: 2026-12-08 21:30:00.000000

"""

from typing import Sequence, Union

from migrations.helper import run_sql_down, run_sql_up


# revision identifiers, used by Alembic.
revision: str = "b7d2e4f1a9c3"
down_revision: Union[str, Sequence[str], None] = "b7e1c2d3a404"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    run_sql_up("add_photo_approval_uniqueness")


def downgrade() -> None:
    run_sql_down("add_photo_approval_uniqueness")
