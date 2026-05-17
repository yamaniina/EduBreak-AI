"""EduBreak AI — メインエントリ。"""
import os
from datetime import date

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from db.schema import init_db
from db import crud
from ai.discovery import chat_discovery
from ai.breakdown import generate_task_tree, save_tree_to_db
from components.tree_view import render_tree
from components.todo_dashboard import render_today_todos
from auth.simple_auth import check_auth, logout

# ─── ページ設定 ───────────────────────────────────────────────
st.set_page_config(
    page_title="EduBreak AI",
    page_icon="🎯",
    layout="wide",
)

# ─── 起動時チェック ───────────────────────────────────────────
if not os.getenv("ANTHROPIC_API_KEY"):
    st.error("`.env`に`ANTHROPIC_API_KEY`を設定してください")
    st.stop()

try:
    init_db()
except Exception as e:
    st.error(f"データベースの初期化に失敗しました: {e}")
    st.stop()

# ─── 認証チェック（未ログインならログイン画面を表示してstop） ───
user = check_auth()
user_id = user["id"]

# ─── session_state 初期化 ─────────────────────────────────────
st.session_state.setdefault("current_view", "today_todos")
st.session_state.setdefault("active_root_id", None)
st.session_state.setdefault("discovery_history", [])
st.session_state.setdefault("discovery_node_id", None)

# ─── サイドバー ───────────────────────────────────────────────
with st.sidebar:
    st.title("🎯 EduBreak AI")

    st.caption(f"👤 {user['display_name']}（{user['role']}）")
    if st.button("ログアウト", use_container_width=True):
        logout()

    st.divider()

    if st.button("📋 今日のTodo", use_container_width=True):
        st.session_state["current_view"] = "today_todos"
        st.rerun()

    if st.button("🌱 新しい目標を立てる", use_container_width=True):
        st.session_state["current_view"] = "new_goal"
        st.session_state["discovery_history"] = []
        st.session_state["discovery_node_id"] = None
        st.rerun()

    if user["role"] == "teacher":
        st.divider()
        st.caption("教員メニュー")
        st.info("生徒一覧（準備中）")

    st.divider()
    st.caption("保存済みの目標")

    roots = crud.get_all_roots(user_id=user_id)
    for root in roots:
        label = root["title"][:20] + "…" if len(root["title"]) > 20 else root["title"]
        if st.button(f"🎯 {label}", key=f"root_{root['id']}", use_container_width=True):
            st.session_state["current_view"] = "tree_view"
            st.session_state["active_root_id"] = root["id"]
            st.rerun()

# ─── View 1: 新規目標入力 ─────────────────────────────────────
if st.session_state["current_view"] == "new_goal":
    st.title("🎯 どんな夢・目標がある？")

    goal_text = st.text_area(
        "目標を入力してください",
        placeholder="例：全国高校生映像コンテストで最優秀賞を獲る",
        height=100,
    )

    if st.button("目標を登録してAIと話す", type="primary", disabled=not goal_text.strip()):
        node_id = crud.create_node(title=goal_text.strip(), layer=0, user_id=user_id)
        st.session_state["discovery_node_id"] = node_id
        st.session_state["active_root_id"] = node_id
        st.session_state["discovery_history"] = []
        st.session_state["current_view"] = "discovery"
        st.rerun()

# ─── View 2: 発見モード（AIヒアリング） ──────────────────────
elif st.session_state["current_view"] == "discovery":
    st.title("💬 AIと目標を具体化しよう")

    node_id = st.session_state["discovery_node_id"]
    if not node_id:
        st.warning("目標が選択されていません。サイドバーから目標を選択してください。")
        st.stop()

    root = crud.get_tree(node_id)
    st.info(f"**目標:** {root.get('title', '')}")

    history = st.session_state["discovery_history"]

    # 最初のAIメッセージを生成
    if not history:
        with st.spinner("AIが準備中..."):
            try:
                reply, is_complete = chat_discovery(root["title"], [])
            except Exception as e:
                st.error(f"AIとの通信に失敗しました。少し待ってから再試行してください。\n{e}")
                st.stop()
        history.append({"role": "assistant", "content": reply})
        crud.save_chat_log(node_id, "assistant", reply)
        st.session_state["discovery_history"] = history
        if is_complete:
            st.session_state["current_view"] = "_breakdown"
            st.rerun()

    # チャット表示
    for msg in history:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])

    # ユーザー入力
    if user_input := st.chat_input("返答を入力してください"):
        history.append({"role": "user", "content": user_input})
        crud.save_chat_log(node_id, "user", user_input)

        with st.spinner("AIが考えています..."):
            try:
                reply, is_complete = chat_discovery(root["title"], history)
            except Exception as e:
                st.error(f"AIとの通信に失敗しました。少し待ってから再試行してください。\n{e}")
                st.stop()

        history.append({"role": "assistant", "content": reply})
        crud.save_chat_log(node_id, "assistant", reply)
        st.session_state["discovery_history"] = history

        if is_complete:
            st.session_state["current_view"] = "_breakdown"
        st.rerun()

# ─── タスク分解（内部遷移） ───────────────────────────────────
elif st.session_state["current_view"] == "_breakdown":
    node_id = st.session_state["discovery_node_id"]
    root = crud.get_tree(node_id)
    history = st.session_state["discovery_history"]

    discovery_summary = "\n".join(
        f"{m['role']}: {m['content']}" for m in history
    )

    with st.spinner("タスクプランを生成中..."):
        try:
            tree = generate_task_tree(root["title"], discovery_summary)
        except Exception as e:
            st.error(f"AIとの通信に失敗しました。少し待ってから再試行してください。\n{e}")
            st.stop()

    if tree:
        today = date.today().isoformat()
        save_tree_to_db(node_id, tree, due_date=today)

    st.session_state["current_view"] = "tree_view"
    st.rerun()

# ─── View 3: タスクツリー + Todoダッシュボード ───────────────
elif st.session_state["current_view"] == "tree_view":
    root_id = st.session_state["active_root_id"]
    if not root_id:
        st.info("サイドバーから目標を選択してください。")
    else:
        tree = crud.get_tree(root_id)
        col_tree, col_todo = st.columns([2, 1])

        with col_tree:
            st.subheader("タスクツリー")
            render_tree(tree)

        with col_todo:
            st.subheader("📋 今日のTodo")
            render_today_todos(user_id=user_id)

# ─── View: 今日のTodo ─────────────────────────────────────────
elif st.session_state["current_view"] == "today_todos":
    st.title("📋 今日のTodo")
    render_today_todos(user_id=user_id)
