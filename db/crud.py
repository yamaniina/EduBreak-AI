"""CRUD操作。"""
import uuid
from datetime import datetime, date
from .schema import get_connection


def _now() -> str:
    return datetime.utcnow().isoformat()


def create_node(
    title: str,
    layer: int,
    parent_id: str | None = None,
    kpi: str | None = None,
    due_date: str | None = None,
    estimated_min: int | None = None,
    user_id: str = "local_user",
) -> str:
    """ノードを作成し、生成したUUIDを返す。

    Args:
        title: ノードのタイトル。
        layer: 階層（0〜4）。
        parent_id: 親ノードのID。Noneなら大目標（Layer 0）。
        kpi: 定量的完了基準。
        due_date: 期限日（ISO8601 DATE形式）。
        estimated_min: 所要時間（分）。
        user_id: ユーザーID。

    Returns:
        生成したノードのUUID文字列。
    """
    node_id = str(uuid.uuid4())
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO nodes (id, parent_id, user_id, title, layer, kpi, due_date, estimated_min, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (node_id, parent_id, user_id, title, layer, kpi, due_date, estimated_min, _now()),
        )
    return node_id


def get_children(parent_id: str) -> list[dict]:
    """指定parent_idの子ノード一覧を返す。

    Args:
        parent_id: 親ノードのID。

    Returns:
        子ノードのdictリスト。
    """
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM nodes WHERE parent_id = ? ORDER BY created_at", (parent_id,)
        ).fetchall()
    return [dict(r) for r in rows]


def get_all_roots(user_id: str = "local_user") -> list[dict]:
    """大目標（parent_id IS NULL）一覧を返す。

    Args:
        user_id: ユーザーID。

    Returns:
        大目標ノードのdictリスト（新しい順）。
    """
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM nodes WHERE parent_id IS NULL AND user_id = ? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_todays_todos(user_id: str = "local_user") -> list[dict]:
    """今日のTodoを返す。

    Layer 4かつstatus='pending'かつdue_date<=todayのノードを返す。

    Args:
        user_id: ユーザーID。

    Returns:
        Todoノードのdictリスト。
    """
    today = date.today().isoformat()
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM nodes
            WHERE layer = 4
              AND status = 'pending'
              AND due_date <= ?
              AND user_id = ?
            ORDER BY due_date, created_at
            """,
            (today, user_id),
        ).fetchall()
    return [dict(r) for r in rows]


def update_status(node_id: str, status: str) -> None:
    """ノードのstatusを更新する。

    Args:
        node_id: 更新対象のノードID。
        status: 新しいstatus（'pending' / 'done' / 'skip'）。
    """
    completed_at = _now() if status == "done" else None
    with get_connection() as conn:
        conn.execute(
            "UPDATE nodes SET status = ?, completed_at = ? WHERE id = ?",
            (status, completed_at, node_id),
        )


def save_chat_log(node_id: str, role: str, content: str) -> None:
    """AI対話ログを保存する。

    Args:
        node_id: 対象ノードのID。
        role: 発話者（'user' / 'assistant'）。
        content: 発話内容。
    """
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO chat_logs (id, node_id, role, content, created_at) VALUES (?, ?, ?, ?, ?)",
            (str(uuid.uuid4()), node_id, role, content, _now()),
        )


def get_chat_logs(node_id: str, limit: int = 5) -> list[dict]:
    """指定ノードの直近limit件の対話ログを返す。

    Args:
        node_id: 対象ノードのID。
        limit: 取得件数上限。

    Returns:
        対話ログのdictリスト（古い順）。
    """
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM chat_logs WHERE node_id = ? ORDER BY created_at DESC LIMIT ?",
            (node_id, limit),
        ).fetchall()
    return list(reversed([dict(r) for r in rows]))


def get_tree(root_id: str) -> dict:
    """再帰的にツリー全体をdict形式で返す。

    Args:
        root_id: ルートノード（大目標）のID。

    Returns:
        ノードdict（'children'キーに子ノードリストを持つ）。
    """
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM nodes WHERE id = ?", (root_id,)).fetchone()
    if not row:
        return {}
    node = dict(row)
    node["children"] = [get_tree(child["id"]) for child in get_children(root_id)]
    return node
