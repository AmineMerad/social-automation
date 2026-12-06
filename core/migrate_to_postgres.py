"""Copy an existing local SQLite database into the configured Postgres database.

Usage:
    DATABASE_URL=postgresql://... python -m core.migrate_to_postgres [path/to/gtm.db]

Refuses to run if the target already has rows, so it can't double-import.
Sequences are reset afterwards so new inserts don't collide with copied ids.
"""
from __future__ import annotations

import sys
from pathlib import Path

import sqlalchemy as sa

from core import db


def migrate(sqlite_path: Path) -> dict[str, int]:
    if db.engine.dialect.name != "postgresql":
        raise SystemExit("DATABASE_URL must point at Postgres")
    if not sqlite_path.exists():
        raise SystemExit(f"{sqlite_path} not found")

    db.init_db()
    src = sa.create_engine(f"sqlite:///{sqlite_path}", future=True)
    tables = db.Base.metadata.sorted_tables
    copied: dict[str, int] = {}

    with src.connect() as sconn, db.engine.begin() as dconn:
        for t in tables:
            if dconn.execute(sa.select(sa.func.count()).select_from(t)).scalar():
                raise SystemExit(f"target table {t.name} is not empty; aborting")
        src_tables = set(sa.inspect(src).get_table_names())
        for t in tables:
            if t.name not in src_tables:
                continue
            cols = {c["name"] for c in sa.inspect(src).get_columns(t.name)}
            use = [c for c in t.columns if c.name in cols]
            rows = [dict(r._mapping) for r in sconn.execute(sa.select(*[sa.column(c.name) for c in use]).select_from(sa.table(t.name)))]
            if rows:
                dconn.execute(t.insert(), rows)
            copied[t.name] = len(rows)
        for t in tables:
            pk = list(t.primary_key.columns)
            if len(pk) == 1 and isinstance(pk[0].type, sa.Integer):
                dconn.execute(sa.text(
                    f"SELECT setval(pg_get_serial_sequence('{t.name}', '{pk[0].name}'), "
                    f"COALESCE((SELECT MAX({pk[0].name}) FROM {t.name}), 0) + 1, false)"
                ))
    return copied


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else db.DB_PATH
    for name, n in migrate(path).items():
        print(f"{name}: {n}")
