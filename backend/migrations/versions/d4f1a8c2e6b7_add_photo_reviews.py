"""add_photo_reviews

Revision ID: d4f1a8c2e6b7
Revises: b7d2e4f1a9c3
Create Date: 2026-12-14 10:00:00.000000

"""

from typing import Sequence, Union

from migrations.helper import run_sql_down, run_sql_up


# revision identifiers, used by Alembic.
revision: str = "d4f1a8c2e6b7"
down_revision: Union[str, Sequence[str], None] = "b7d2e4f1a9c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    run_sql_up("add_photo_reviews")


def downgrade() -> None:
    run_sql_down("add_photo_reviews")
