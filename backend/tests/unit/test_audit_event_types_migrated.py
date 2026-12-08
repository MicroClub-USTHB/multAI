"""Every audit event type the code sends must exist in the database enum,
or the audit worker cannot insert it."""

import re
from pathlib import Path

from app.core.constant import AuditEventType

MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations" / "sql" / "up"


def _enum_values_in_migrations() -> set[str]:
    values: set[str] = set()
    for sql in MIGRATIONS.glob("*.sql"):
        text = sql.read_text()
        created = re.search(
            r"CREATE TYPE\s+(?:public\.)?audit_event_type\s+AS\s+ENUM\s*\((.*?)\)",
            text,
            re.S | re.I,
        )
        if created:
            values.update(re.findall(r"'([^']+)'", created.group(1)))
        values.update(
            re.findall(
                r"ALTER TYPE\s+(?:public\.)?audit_event_type\s+ADD VALUE"
                r"(?:\s+IF NOT EXISTS)?\s+'([^']+)'",
                text,
                re.I,
            )
        )
    return values


def test_every_audit_event_type_has_a_migration() -> None:
    in_db = _enum_values_in_migrations()
    assert in_db, "no audit_event_type found in the migrations"
    missing = sorted(t.value for t in AuditEventType if t.value not in in_db)
    assert not missing, f"add a migration for these audit event types: {missing}"
