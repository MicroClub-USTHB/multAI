"""add low-confidence photo review state

Revision ID: 9f41b23c7a6d
Revises: ac8052b7ebd2
Create Date: 2026-12-09

"""
from typing import Sequence, Union

from migrations.helper import run_sql_down, run_sql_up


revision: str = "9f41b23c7a6d"
down_revision: Union[str, Sequence[str], None] = "ac8052b7ebd2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    run_sql_up("add_low_confidence_photo_review")


def downgrade() -> None:
    run_sql_down("add_low_confidence_photo_review")
