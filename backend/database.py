import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).with_name("sevasakhi.db")

def connect():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    con = connect()
    con.executescript("""
    PRAGMA foreign_keys = ON;
    CREATE TABLE IF NOT EXISTS sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        language TEXT NOT NULL,
        question TEXT,
        response TEXT,
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS agent_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id INTEGER,
        agent_name TEXT,
        status TEXT,
        input_summary TEXT,
        output_summary TEXT,
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS eligibility_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id INTEGER,
        scheme_id TEXT,
        details TEXT,
        result TEXT,
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS document_states (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id INTEGER,
        scheme_id TEXT,
        document_key TEXT,
        available INTEGER,
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS source_references (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id INTEGER,
        scheme_id TEXT,
        source_title TEXT,
        source_url TEXT,
        verified_at TEXT,
        source_status TEXT,
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS guidance_workflows (
        session_id INTEGER NOT NULL,
        scheme_id TEXT NOT NULL,
        language TEXT NOT NULL,
        eligibility_status TEXT,
        eligibility_details TEXT NOT NULL DEFAULT '{}',
        document_readiness TEXT NOT NULL DEFAULT '{}',
        guidance TEXT,
        current_step INTEGER NOT NULL DEFAULT 0,
        updated_at TEXT DEFAULT (datetime('now')),
        PRIMARY KEY (session_id, scheme_id)
    );
    CREATE INDEX IF NOT EXISTS idx_agent_runs_session ON agent_runs(session_id);
    CREATE INDEX IF NOT EXISTS idx_eligibility_session ON eligibility_results(session_id);
    CREATE INDEX IF NOT EXISTS idx_documents_session ON document_states(session_id);
    CREATE INDEX IF NOT EXISTS idx_sources_session ON source_references(session_id);
    """)
    workflow_columns = {row["name"] for row in con.execute("PRAGMA table_info(guidance_workflows)")}
    if "eligibility_details" not in workflow_columns:
        con.execute("""
            ALTER TABLE guidance_workflows
            ADD COLUMN eligibility_details TEXT NOT NULL DEFAULT '{}'
        """)
    con.commit()
    con.close()
