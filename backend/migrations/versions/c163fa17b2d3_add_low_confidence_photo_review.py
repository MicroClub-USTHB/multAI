"""add low-confidence photo review state

Revision ID: c163fa17b2d3
Revises: b7d2e4f1a9c3
Create Date: 2026-12-10

"""
from typing import Sequence, Union

from migrations.helper import run_sql_down, run_sql_up


revision: str = "c163fa17b2d3"
down_revision: Union[str, Sequence[str], None] = "b7d2e4f1a9c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    run_sql_up("add_low_confidence_photo_review")


def downgrade() -> None:
    run_sql_down("add_low_confidence_photo_review")
