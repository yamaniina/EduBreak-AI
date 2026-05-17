"""今日のTodoダッシュボード。"""
import streamlit as st
from db import crud


def render_today_todos(user_id: str = "local_user") -> None:
    """今日のTodo一覧を表示する。

    Layer 4かつstatus='pending'かつdue_date<=todayのノードを対象とする。

    Args:
        user_id: ユーザーID。

    各Todo行の表示:
        - チェックボックス（完了でstatus=doneに更新）
        - タスクタイトル
        - 所要時間バッジ
        - 「スキップ」ボタン（status=skipに更新）
    """
    todos = crud.get_todays_todos(user_id=user_id)

    if not todos:
        st.info("今日やることはまだ登録されていません")
        return

    all_done = True
    for todo in todos:
        col1, col2 = st.columns([5, 1])
        with col1:
            label = todo["title"]
            if todo.get("estimated_min"):
                label += f"  `{todo['estimated_min']}分`"
            checked = st.checkbox(label, key=f"todo_{todo['id']}")
            if checked:
                crud.update_status(todo["id"], "done")
                st.rerun()
            else:
                all_done = False
        with col2:
            if st.button("スキップ", key=f"skip_{todo['id']}"):
                crud.update_status(todo["id"], "skip")
                st.rerun()

    if all_done and todos:
        st.success("🎉 今日のTodo、全部終わった！")
