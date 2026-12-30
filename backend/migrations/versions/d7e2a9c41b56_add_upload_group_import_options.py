"""add upload group import options

Revision ID: d7e2a9c41b56
Revises: c4f7a2d9e8b1
Create Date: 2026-12-30

"""

from typing import Sequence, Union

from migrations.helper import run_sql_down, run_sql_up


revision: str = "d7e2a9c41b56"
down_revision: Union[str, Sequence[str], None] = "c4f7a2d9e8b1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    run_sql_up("add_upload_group_import_options")


def downgrade() -> None:
    run_sql_down("add_upload_group_import_options")
