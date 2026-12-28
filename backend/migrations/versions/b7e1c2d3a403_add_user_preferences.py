"""add_user_preferences

Revision ID: b7e1c2d3a403
Revises: b7e1c2d3a402
Create Date: 2026-12-08 23:30:00.000000

"""

from typing import Sequence, Union

from migrations.helper import run_sql_down, run_sql_up


# revision identifiers, used by Alembic.
revision: str = "b7e1c2d3a403"
down_revision: Union[str, Sequence[str], None] = "b7e1c2d3a402"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    run_sql_up("add_user_preferences")


def downgrade() -> None:
    run_sql_down("add_user_preferences")
