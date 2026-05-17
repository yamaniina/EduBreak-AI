"""発見モード：AIヒアリング対話ロジック。"""
import anthropic

_client: anthropic.Anthropic | None = None

MODEL = "claude-sonnet-4-20250514"
DISCOVERY_COMPLETE_TAG = "[DISCOVERY_COMPLETE]"

DISCOVERY_SYSTEM_PROMPT = """
あなたは高校生の目標達成を支援する教育コーチAIです。
生徒が入力した大目標に対して、「MECE（漏れなく重複なく）に分解するために
不足している情報」を3つ以内の質問で引き出してください。

ルール：
- 質問は高校生にわかりやすい言葉で、1問ずつ出す
- 専門用語は使わない
- 完了基準（いつまでに・何をもって達成か）が定義できたら
  「[DISCOVERY_COMPLETE]」というタグを文末に付けて宣言する
- それまでは絶対に[DISCOVERY_COMPLETE]を出力しない

出力例（完了前）：
「いつまでに達成したいですか？具体的な日付や時期があれば教えてください。」

出力例（完了時）：
「ありがとう！目標がはっきりしましたね。では計画を作っていきます！[DISCOVERY_COMPLETE]」
"""


def _get_client() -> anthropic.Anthropic:
    """Anthropicクライアントのシングルトンを返す。"""
    global _client
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


def chat_discovery(goal_text: str, chat_history: list[dict]) -> tuple[str, bool]:
    """発見モードの対話を1ターン進める。

    Args:
        goal_text: 生徒が入力した大目標テキスト。
        chat_history: [{"role": "user"/"assistant", "content": "..."}] の履歴。

    Returns:
        (AIの返答テキスト, 発見フェーズ完了かどうかのbool)。
        [DISCOVERY_COMPLETE] タグが含まれていたらTrueを返す。
    """
    messages = [
        {"role": "user", "content": f"私の目標：{goal_text}"},
        *chat_history,
    ]

    response = _get_client().messages.create(
        model=MODEL,
        max_tokens=500,
        system=DISCOVERY_SYSTEM_PROMPT,
        messages=messages,
    )

    reply = response.content[0].text
    is_complete = DISCOVERY_COMPLETE_TAG in reply
    clean_reply = reply.replace(DISCOVERY_COMPLETE_TAG, "").strip()
    return clean_reply, is_complete
