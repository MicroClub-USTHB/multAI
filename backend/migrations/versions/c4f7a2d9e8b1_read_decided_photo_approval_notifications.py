"""read decided photo approval notifications

Revision ID: c4f7a2d9e8b1
Revises: b8e3f1c6d2a4
Create Date: 2026-12-17

"""

from typing import Sequence, Union

from migrations.helper import run_sql_down, run_sql_up


revision: str = "c4f7a2d9e8b1"
down_revision: Union[str, Sequence[str], None] = "b8e3f1c6d2a4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    run_sql_up("read_decided_photo_approval_notifications")


def downgrade() -> None:
    run_sql_down("read_decided_photo_approval_notifications")
