import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reddit_id TEXT NOT NULL UNIQUE,
    subreddit TEXT NOT NULL,
    author TEXT,
    title TEXT NOT NULL,
    body TEXT,
    url TEXT NOT NULL,
    permalink TEXT NOT NULL,
    created_utc INTEGER,
    score INTEGER DEFAULT 0,
    intent_score INTEGER NOT NULL,
    matched_keywords TEXT NOT NULL,
    source_query TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'new',
    notes TEXT,
    last_contacted_at TEXT,
    inserted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

INDEXES = """
CREATE INDEX IF NOT EXISTS idx_leads_intent_score ON leads(intent_score DESC);
CREATE INDEX IF NOT EXISTS idx_leads_subreddit ON leads(subreddit);
CREATE INDEX IF NOT EXISTS idx_leads_status ON leads(status);
CREATE INDEX IF NOT EXISTS idx_leads_inserted_at ON leads(inserted_at DESC);
"""

MIGRATIONS = [
    "ALTER TABLE leads ADD COLUMN status TEXT NOT NULL DEFAULT 'new'",
    "ALTER TABLE leads ADD COLUMN notes TEXT",
    "ALTER TABLE leads ADD COLUMN last_contacted_at TEXT",
]


class LeadStore:
    def __init__(self, database_path: Path):
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.init()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.database_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA)
            existing_columns = {
                row["name"] for row in conn.execute("PRAGMA table_info(leads)").fetchall()
            }
            for statement in MIGRATIONS:
                column_name = statement.split(" ADD COLUMN ", 1)[1].split(" ", 1)[0]
                if column_name not in existing_columns:
                    conn.execute(statement)
            conn.executescript(INDEXES)

    def upsert_leads(self, leads: list[dict[str, Any]]) -> int:
        if not leads:
            return 0

        saved = 0
        with self.connect() as conn:
            for lead in leads:
                cursor = conn.execute(
                    """
                    INSERT OR IGNORE INTO leads (
                        reddit_id, subreddit, author, title, body, url, permalink,
                        created_utc, score, intent_score, matched_keywords, source_query
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        lead["reddit_id"],
                        lead["subreddit"],
                        lead.get("author"),
                        lead["title"],
                        lead.get("body"),
                        lead["url"],
                        lead["permalink"],
                        lead.get("created_utc"),
                        lead.get("score", 0),
                        lead["intent_score"],
                        ",".join(lead["matched_keywords"]),
                        lead["source_query"],
                    ),
                )
                saved += cursor.rowcount
        return saved

    def list_leads(
        self,
        limit: int = 50,
        min_intent_score: int = 1,
        subreddit: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        params: list[Any] = [min_intent_score]
        subreddit_filter = ""
        if subreddit:
            subreddit_filter = "AND subreddit = ?"
            params.append(subreddit)
        status_filter = ""
        if status:
            status_filter = "AND status = ?"
            params.append(status)

        params.append(limit)
        with self.connect() as conn:
            rows = conn.execute(
                f"""
                SELECT *
                FROM leads
                WHERE intent_score >= ?
                {subreddit_filter}
                {status_filter}
                ORDER BY intent_score DESC, created_utc DESC
                LIMIT ?
                """,
                params,
            ).fetchall()

        return [dict(row) for row in rows]

    def update_lead_status(
        self,
        lead_id: int,
        status: str,
        notes: str | None = None,
        last_contacted_at: str | None = None,
    ) -> dict[str, Any] | None:
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE leads
                SET status = ?,
                    notes = COALESCE(?, notes),
                    last_contacted_at = COALESCE(?, last_contacted_at)
                WHERE id = ?
                """,
                (status, notes, last_contacted_at, lead_id),
            )
            row = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()

        if row is None:
            return None
        return dict(row)

    def stats(self) -> dict[str, Any]:
        with self.connect() as conn:
            total = conn.execute("SELECT COUNT(*) AS total FROM leads").fetchone()["total"]
            by_subreddit = conn.execute(
                """
                SELECT subreddit, COUNT(*) AS total
                FROM leads
                GROUP BY subreddit
                ORDER BY total DESC
                LIMIT 20
                """
            ).fetchall()
        return {
            "total_leads": total,
            "top_subreddits": [dict(row) for row in by_subreddit],
        }
