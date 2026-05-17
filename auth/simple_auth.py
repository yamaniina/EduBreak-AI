"""Phase 2 簡易パスワード認証。st.secrets を使って認証を行う。"""
import hashlib

import streamlit as st


def _hash(password: str) -> str:
    """パスワードをSHA-256ハッシュ化して返す。

    Args:
        password: 平文パスワード。

    Returns:
        SHA-256ハッシュ文字列。
    """
    return hashlib.sha256(password.encode()).hexdigest()


def render_login() -> None:
    """ログイン画面を表示する。

    認証成功時は st.session_state["user_info"] にユーザー情報を保存して st.rerun()。
    認証失敗時は st.error を表示する。
    """
    st.markdown(
        "<h1 style='text-align:center;'>🎯 EduBreak AI</h1>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "<p style='text-align:center; color:gray;'>〜 生徒が自走する学びの仕組みを、AIで実装する 〜</p>",
        unsafe_allow_html=True,
    )
    st.divider()

    col_l, col_c, col_r = st.columns([1, 2, 1])
    with col_c:
        user_id = st.text_input("ユーザーID", placeholder="例: user001")
        password = st.text_input("パスワード", type="password")

        if st.button("ログイン", type="primary", use_container_width=True):
            _do_login(user_id.strip(), password)

        st.markdown(
            "<p style='text-align:center; color:gray; font-size:0.85em; margin-top:2em;'>"
            "城東高校 映像クリエイター部パイロット版</p>",
            unsafe_allow_html=True,
        )


def _do_login(user_id: str, password: str) -> None:
    """ログイン処理を行う。

    Args:
        user_id: 入力されたユーザーID。
        password: 入力された平文パスワード。
    """
    try:
        users = st.secrets.get("users", {})
    except Exception:
        st.error("認証設定が読み込めませんでした。管理者に連絡してください。")
        return

    if user_id not in users:
        st.error("ユーザーIDまたはパスワードが違います")
        return

    user_data = users[user_id]
    role = user_data.get("role", "student")

    try:
        auth_cfg = st.secrets.get("auth", {})
        expected_password = auth_cfg.get(f"{role}_password", "")
    except Exception:
        st.error("認証設定が読み込めませんでした。管理者に連絡してください。")
        return

    if not expected_password or password != expected_password:
        st.error("ユーザーIDまたはパスワードが違います")
        return

    st.session_state["user_info"] = {
        "id": user_id,
        "display_name": user_data.get("name", user_id),
        "role": role,
    }
    st.rerun()


def check_auth() -> dict:
    """認証状態を確認する。app.py の先頭で必ず呼ぶ。

    Returns:
        認証済みの場合: user_info dict（id / display_name / role）。
        未認証の場合: render_login() を呼んで st.stop()。
    """
    if "user_info" not in st.session_state:
        render_login()
        st.stop()
    return st.session_state["user_info"]


def logout() -> None:
    """ログアウト処理。session_state を全クリアして再ログイン画面へ。"""
    st.session_state.clear()
    st.rerun()
