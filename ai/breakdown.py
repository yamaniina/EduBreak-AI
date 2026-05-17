"""タスク分解：JSON生成ロジック。"""
import json
import re
import anthropic
from db import crud

_client: anthropic.Anthropic | None = None

MODEL = "claude-sonnet-4-20250514"

BREAKDOWN_SYSTEM_PROMPT = """
あなたは高校生の目標達成を支援する教育コーチAIです。
以下の確定した目標情報をもとに、実行可能なタスクツリーを生成してください。

出力形式：
- 必ずJSON配列のみを出力する（前後の説明・マークダウン不要）
- 以下の構造に従う

[
  {
    "layer": 2,
    "title": "フェーズ名（例：脚本作成フェーズ）",
    "children": [
      {
        "layer": 3,
        "title": "アクション名（例：登場人物の設定を決める）",
        "children": [
          {
            "layer": 4,
            "title": "今日のTodo（動詞始まり・誰でも今すぐ着手できる）",
            "estimated_min": 30
          }
        ]
      }
    ]
  }
]

制約：
- Layer 4のtitleは必ず動詞始まり（「〜する」「〜を調べる」形式）
- 1タスクの estimated_min は最大120分
- Layer 2は2〜4個、Layer 3は各2〜3個、Layer 4は各1〜2個が目安
- 高校生が今日から実行できるレベルまで具体化する
"""


def _get_client() -> anthropic.Anthropic:
    """Anthropicクライアントのシングルトンを返す。"""
    global _client
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


def generate_task_tree(goal_text: str, discovery_summary: str) -> list[dict]:
    """発見モードで確定した目標情報をもとにタスクツリーを生成する。

    Args:
        goal_text: 大目標テキスト。
        discovery_summary: 発見モードの対話から得られた完了基準・制約条件のサマリー。

    Returns:
        BREAKDOWN_SYSTEM_PROMPTで定義したJSON構造のdictリスト。
        JSONパースエラー時は空リストを返す。
    """
    prompt = f"大目標：{goal_text}\n\n発見モードで確認した内容：\n{discovery_summary}"

    response = _get_client().messages.create(
        model=MODEL,
        max_tokens=2000,
        system=BREAKDOWN_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = response.content[0].text

    # ```json ... ``` ブロックを除去
    raw = re.sub(r"```json\s*", "", raw)
    raw = re.sub(r"```\s*", "", raw)

    try:
        return json.loads(raw.strip())
    except json.JSONDecodeError:
        import streamlit as st
        st.warning("タスク生成に失敗しました。もう一度試してください。")
        print(f"[breakdown] JSONパースエラー: {raw[:200]}")
        return []


def save_tree_to_db(root_node_id: str, tree: list[dict], due_date: str | None = None) -> None:
    """generate_task_treeの戻り値をDBに再帰的に保存する。

    Args:
        root_node_id: 大目標（Layer 0）のnode id。
        tree: generate_task_treeの戻り値。
        due_date: Layer 4タスクに設定する期限日（ISO8601 DATE）。
    """
    def _save_nodes(nodes: list[dict], parent_id: str) -> None:
        for node in nodes:
            node_id = crud.create_node(
                title=node["title"],
                layer=node["layer"],
                parent_id=parent_id,
                estimated_min=node.get("estimated_min"),
                due_date=due_date if node["layer"] == 4 else None,
            )
            if "children" in node:
                _save_nodes(node["children"], node_id)

    _save_nodes(tree, root_node_id)
