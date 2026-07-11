"""SQLAlchemy engine + session management (SQLite, single file)."""
from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session

from .config import BASE_DIR

DB_PATH = BASE_DIR / "data" / "app.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(
    f"sqlite:///{DB_PATH}",
    connect_args={"check_same_thread": False},
    future=True,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    # Import models so they are registered on Base before create_all.
    from . import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    migrate_schema()


def migrate_schema() -> None:
    """Add columns to existing SQLite tables when upgrading in-place."""
    import sqlite3

    cols_contract = {
        "contract_type": "TEXT",
        "user_selected_contract_type": "TEXT",
        "suggested_contract_type": "TEXT",
        "type_confirmation_required": "INTEGER",
        "template_match_id": "TEXT",
        "template_match_name": "TEXT",
        "template_similarity": "REAL",
        "template_match_low_confidence": "INTEGER",
    }
    cols_finding = {
        "is_missing_clause": "INTEGER NOT NULL DEFAULT 0",
        "is_weak_clause": "INTEGER NOT NULL DEFAULT 0",
        "rule_id": "TEXT",
        "standard_reference": "TEXT",
        "coverage_evidence": "TEXT",
        "contract_sections": "TEXT",
    }
    cols_policy = {
        "draft_sections": "TEXT",
        "draft_updated_at": "TEXT",
    }
    with sqlite3.connect(DB_PATH) as conn:
        existing_contract = {r[1] for r in conn.execute("PRAGMA table_info(contracts)")}
        for col, typ in cols_contract.items():
            if col not in existing_contract:
                conn.execute(f"ALTER TABLE contracts ADD COLUMN {col} {typ}")
        existing_finding = {r[1] for r in conn.execute("PRAGMA table_info(findings)")}
        for col, typ in cols_finding.items():
            if col not in existing_finding:
                conn.execute(f"ALTER TABLE findings ADD COLUMN {col} {typ}")
        existing_policy = {r[1] for r in conn.execute("PRAGMA table_info(policy_templates)")}
        for col, typ in cols_policy.items():
            if col not in existing_policy:
                conn.execute(f"ALTER TABLE policy_templates ADD COLUMN {col} {typ}")
        _migrate_findings_nullable_clause_id(conn)
        _migrate_chat_sessions_and_messages(conn)
        conn.commit()


def _migrate_chat_sessions_and_messages(conn) -> None:
    """Add general chat sessions and nullable contract_id on chat_messages."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chat_sessions (
            id TEXT NOT NULL PRIMARY KEY,
            company_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            title VARCHAR(255) NOT NULL DEFAULT 'Text chat',
            created_at DATETIME,
            updated_at DATETIME,
            FOREIGN KEY(company_id) REFERENCES companies (id),
            FOREIGN KEY(user_id) REFERENCES users (id)
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS ix_chat_sessions_company_id ON chat_sessions (company_id)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS ix_chat_sessions_user_id ON chat_sessions (user_id)"
    )

    cols = {r[1]: r for r in conn.execute("PRAGMA table_info(chat_messages)")}
    if not cols:
        return
    if "session_id" in cols and cols["contract_id"][3] == 0:
        return

    conn.executescript(
        """
        PRAGMA foreign_keys=OFF;
        BEGIN;
        CREATE TABLE chat_messages__new (
            id INTEGER NOT NULL PRIMARY KEY,
            contract_id INTEGER,
            session_id TEXT,
            role VARCHAR(16) NOT NULL,
            content TEXT NOT NULL DEFAULT '',
            created_at DATETIME,
            FOREIGN KEY(contract_id) REFERENCES contracts (id),
            FOREIGN KEY(session_id) REFERENCES chat_sessions (id)
        );
        INSERT INTO chat_messages__new (id, contract_id, session_id, role, content, created_at)
        SELECT id, contract_id, NULL, role, content, created_at FROM chat_messages;
        DROP TABLE chat_messages;
        ALTER TABLE chat_messages__new RENAME TO chat_messages;
        CREATE INDEX IF NOT EXISTS ix_chat_messages_contract_id ON chat_messages (contract_id);
        CREATE INDEX IF NOT EXISTS ix_chat_messages_session_id ON chat_messages (session_id);
        COMMIT;
        PRAGMA foreign_keys=ON;
        """
    )


def _migrate_findings_nullable_clause_id(conn) -> None:
    """SQLite cannot relax NOT NULL via ALTER; rebuild findings when needed."""
    rows = conn.execute("PRAGMA table_info(findings)").fetchall()
    if not rows:
        return
    clause_col = next((r for r in rows if r[1] == "clause_id"), None)
    if clause_col is None or clause_col[3] == 0:
        return

    conn.executescript(
        """
        PRAGMA foreign_keys=OFF;
        BEGIN;
        CREATE TABLE findings__new (
            id INTEGER NOT NULL PRIMARY KEY,
            contract_id INTEGER NOT NULL,
            clause_id INTEGER,
            agent VARCHAR(32) NOT NULL,
            is_risk BOOLEAN NOT NULL,
            severity VARCHAR(16),
            rationale TEXT NOT NULL,
            policy_reference TEXT,
            recommendation TEXT,
            is_missing_clause INTEGER NOT NULL DEFAULT 0,
            is_weak_clause INTEGER NOT NULL DEFAULT 0,
            rule_id TEXT,
            standard_reference TEXT,
            FOREIGN KEY(contract_id) REFERENCES contracts (id),
            FOREIGN KEY(clause_id) REFERENCES clauses (id)
        );
        INSERT INTO findings__new (
            id, contract_id, clause_id, agent, is_risk, severity, rationale,
            policy_reference, recommendation, is_missing_clause, is_weak_clause, rule_id, standard_reference
        )
        SELECT
            id, contract_id, clause_id, agent, is_risk, severity, rationale,
            policy_reference, recommendation,
            COALESCE(is_missing_clause, 0), COALESCE(is_weak_clause, 0), rule_id, standard_reference
        FROM findings;
        DROP TABLE findings;
        ALTER TABLE findings__new RENAME TO findings;
        CREATE INDEX IF NOT EXISTS ix_findings_contract_id ON findings (contract_id);
        CREATE INDEX IF NOT EXISTS ix_findings_clause_id ON findings (clause_id);
        COMMIT;
        PRAGMA foreign_keys=ON;
        """
    )
