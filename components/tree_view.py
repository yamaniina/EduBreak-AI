"""タスクツリー表示コンポーネント。"""
import streamlit as st
from db import crud


def render_tree(node: dict, depth: int = 0) -> None:
    """再帰的にタスクツリーをインデント表示する。

    Args:
        node: ノードdict（'children'キーに子リストを持つ）。
        depth: 現在の深さ（再帰呼び出し用）。

    表示ルール:
        - Layer 0: 🎯 タイトル（大見出し）
        - Layer 1: ✅ KPI（サブ見出し）
        - Layer 2: 📁 フェーズ名（expander）
        - Layer 3: 📌 アクション名（expander内リスト）
        - Layer 4: ☐/☑ Todo（チェックボックス、クリックでstatus更新）
    """
    layer = node.get("layer", 0)
    title = node.get("title", "")
    status = node.get("status", "pending")
    children = node.get("children", [])

    if layer == 0:
        st.markdown(f"## 🎯 {title}")
        for child in children:
            render_tree(child, depth + 1)

    elif layer == 1:
        st.markdown(f"### ✅ {title}")
        for child in children:
            render_tree(child, depth + 1)

    elif layer == 2:
        with st.expander(f"📁 {title}", expanded=True):
            for child in children:
                render_tree(child, depth + 1)

    elif layer == 3:
        st.markdown(f"**📌 {title}**")
        for child in children:
            render_tree(child, depth + 1)

    elif layer == 4:
        is_done = status == "done"
        label = f"~~{title}~~" if is_done else title
        if estimated := node.get("estimated_min"):
            label += f" `{estimated}分`"

        checked = st.checkbox(
            label,
            value=is_done,
            key=f"tree_todo_{node['id']}",
            disabled=is_done,
        )
        if checked and not is_done:
            crud.update_status(node["id"], "done")
            st.rerun()
