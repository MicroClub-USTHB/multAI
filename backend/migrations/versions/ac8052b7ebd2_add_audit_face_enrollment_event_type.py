"""add_audit_face_enrollment_event_type

Revision ID: ac8052b7ebd2
Revises: a1c4e7d90b23
Create Date: 2026-12-06 09:54:25.228458

"""

from typing import Sequence, Union

from migrations.helper import run_sql_down, run_sql_up


# revision identifiers, used by Alembic.
revision: str = "ac8052b7ebd2"
down_revision: Union[str, Sequence[str], None] = "a1c4e7d90b23"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    run_sql_up("add_audit_face_enrollment_event_type")


def downgrade() -> None:
    run_sql_down("add_audit_face_enrollment_event_type")
