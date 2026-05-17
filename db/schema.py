"""SQLiteテーブル定義と初期化。"""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "edubreak.db"


def get_connection() -> sqlite3.Connection:
    """DB接続を返す。Row形式でdictライクにアクセス可能。"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """アプリ起動時に必ず呼ぶ。テーブルが存在しなければ作成。"""
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS nodes (
                id              TEXT PRIMARY KEY,
                parent_id       TEXT,
                user_id         TEXT NOT NULL DEFAULT 'local_user',
                title           TEXT NOT NULL,
                layer           INTEGER NOT NULL,
                status          TEXT NOT NULL DEFAULT 'pending',
                kpi             TEXT,
                due_date        TEXT,
                estimated_min   INTEGER,
                created_at      TEXT NOT NULL,
                completed_at    TEXT,
                FOREIGN KEY (parent_id) REFERENCES nodes(id)
            );

            CREATE TABLE IF NOT EXISTS chat_logs (
                id          TEXT PRIMARY KEY,
                node_id     TEXT NOT NULL,
                role        TEXT NOT NULL,
                content     TEXT NOT NULL,
                created_at  TEXT NOT NULL,
                FOREIGN KEY (node_id) REFERENCES nodes(id)
            );
        """)
