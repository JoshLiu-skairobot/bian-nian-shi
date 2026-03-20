"""
SQLite database setup and session management.
"""

import sqlite3
import os
from contextlib import contextmanager
from typing import Generator

from .config import get_config

_DB_INITIALIZED = False


def get_db_path() -> str:
    return get_config().db_path


def init_db():
    """Create all tables if they don't exist."""
    global _DB_INITIALIZED
    if _DB_INITIALIZED:
        return

    db_path = get_db_path()
    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    with sqlite3.connect(db_path) as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                genre TEXT DEFAULT '',
                synopsis TEXT DEFAULT '',
                viking_uri TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS chapters (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                order_index INTEGER NOT NULL,
                ov_uri TEXT DEFAULT '',
                content_json TEXT DEFAULT '{}',
                content_text TEXT DEFAULT '',
                word_count INTEGER DEFAULT 0,
                status TEXT DEFAULT 'draft',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS characters (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                ov_uri TEXT DEFAULT '',
                aliases TEXT DEFAULT '[]',
                description TEXT DEFAULT '',
                personality TEXT DEFAULT '',
                background TEXT DEFAULT '',
                relationships TEXT DEFAULT '[]',
                portrait_url TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS timeline_events (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                label TEXT NOT NULL,
                ov_uri TEXT DEFAULT '',
                description TEXT DEFAULT '',
                character_ids TEXT DEFAULT '[]',
                chapter_id TEXT DEFAULT '',
                order_index INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS chat_messages (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                chapter_id TEXT DEFAULT '',
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                context_sources TEXT DEFAULT '[]',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS editor_reviews (
                id TEXT PRIMARY KEY,
                chapter_id TEXT NOT NULL REFERENCES chapters(id) ON DELETE CASCADE,
                issues TEXT NOT NULL DEFAULT '[]',
                summary TEXT DEFAULT '',
                extracted_claims TEXT NOT NULL DEFAULT '[]',
                writeback_confirmed_at TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS images (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                chapter_id TEXT DEFAULT '',
                prompt TEXT DEFAULT '',
                file_path TEXT NOT NULL,
                comfyui_workflow TEXT DEFAULT '{}',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS knowledge_map_edges (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                source_id TEXT NOT NULL,
                target_id TEXT NOT NULL,
                source_ov_uri TEXT DEFAULT '',
                target_ov_uri TEXT DEFAULT '',
                type TEXT NOT NULL DEFAULT 'related_to',
                label TEXT DEFAULT '',
                reason TEXT DEFAULT '',
                metadata TEXT NOT NULL DEFAULT '{}',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE INDEX IF NOT EXISTS idx_chapters_project ON chapters(project_id);
            CREATE INDEX IF NOT EXISTS idx_characters_project ON characters(project_id);
            CREATE INDEX IF NOT EXISTS idx_timeline_project ON timeline_events(project_id);
            CREATE INDEX IF NOT EXISTS idx_chat_project ON chat_messages(project_id);
            CREATE INDEX IF NOT EXISTS idx_reviews_chapter ON editor_reviews(chapter_id);
            CREATE INDEX IF NOT EXISTS idx_images_project ON images(project_id);
            CREATE INDEX IF NOT EXISTS idx_knowledge_edges_project ON knowledge_map_edges(project_id);
        """)

        _ensure_column(conn, "chapters", "ov_uri", "TEXT DEFAULT ''")
        _ensure_column(conn, "characters", "ov_uri", "TEXT DEFAULT ''")
        _ensure_column(conn, "timeline_events", "ov_uri", "TEXT DEFAULT ''")
        _ensure_column(conn, "chat_messages", "chapter_id", "TEXT DEFAULT ''")
        _ensure_column(conn, "editor_reviews", "extracted_claims", "TEXT NOT NULL DEFAULT '[]'")
        _ensure_column(conn, "editor_reviews", "writeback_confirmed_at", "TEXT DEFAULT ''")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_chat_project_chapter_created "
            "ON chat_messages(project_id, chapter_id, created_at)"
        )

    _DB_INITIALIZED = True


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, ddl: str):
    columns = {
        row[1]
        for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
    }
    if column not in columns:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


@contextmanager
def get_db() -> Generator[sqlite3.Connection, None, None]:
    """Get a database connection with row_factory set."""
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
