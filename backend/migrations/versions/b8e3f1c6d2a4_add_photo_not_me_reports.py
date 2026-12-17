"""add photo not-me reports

Revision ID: b8e3f1c6d2a4
Revises: a7d4c2e9b1f6
Create Date: 2026-12-17

"""
from typing import Sequence, Union

from migrations.helper import run_sql_down, run_sql_up


revision: str = "b8e3f1c6d2a4"
down_revision: Union[str, Sequence[str], None] = "a7d4c2e9b1f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    run_sql_up("add_photo_not_me_reports")


def downgrade() -> None:
    run_sql_down("add_photo_not_me_reports")
