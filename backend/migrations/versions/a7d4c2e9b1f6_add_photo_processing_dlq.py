"""add photo processing dead-letter queue

Revision ID: a7d4c2e9b1f6
Revises: c163fa17b2d3
Create Date: 2026-12-15

"""
from typing import Sequence, Union

from migrations.helper import run_sql_down, run_sql_up


revision: str = "a7d4c2e9b1f6"
down_revision: Union[str, Sequence[str], None] = "c163fa17b2d3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    run_sql_up("add_photo_processing_dlq")


def downgrade() -> None:
    run_sql_down("add_photo_processing_dlq")
