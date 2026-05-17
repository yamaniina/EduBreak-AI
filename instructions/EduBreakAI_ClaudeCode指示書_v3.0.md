# EduBreak AI — Claude Code 実装指示書 v3.0
**Phase 1 MVP：ローカル動作版 ／ Phase 2：簡易パスワード認証 ／ Phase 3：Microsoft Azure AD認証**

---

## 📋 このドキュメントの使い方

Claude Code のチャット欄に、このファイルを丸ごとペーストして送信する。  
セクションごとに分割して投げてもよい（推奨順序：環境 → DB → AI → UI）。

---

## 🎯 ゴール定義

> 生徒が「大きな夢・目標」を入力すると、AIとの対話を経て  
> 「今日やるべきTodo」まで自動分解されるStreamlitアプリを作る。

### 完了基準（MVP）

- [ ] 大目標を入力 → Claude API経由でAIヒアリング（発見モード）が動く
- [ ] 発見モード完了 → Layer 2〜4のタスクツリーがJSON形式で生成される
- [ ] タスクツリーがStreamlit上でインデント表示される
- [ ] 今日のTodoダッシュボード（Layer 4のみ）が表示される
- [ ] 進捗チェック（Complete/Skip）がSQLiteに保存される
- [ ] セッションをまたいでも目標・進捗が保持される

---

## 🗂️ プロジェクト構造（作成すること）

```
edubreak_ai/
├── app.py                  # Streamlitメインエントリ
├── db/
│   ├── __init__.py
│   ├── schema.py           # SQLiteテーブル定義・初期化
│   └── crud.py             # CRUD操作
├── ai/
│   ├── __init__.py
│   ├── discovery.py        # 発見モード：ヒアリング対話ロジック
│   └── breakdown.py        # タスク分解：JSON生成ロジック
├── components/
│   ├── __init__.py
│   ├── tree_view.py        # タスクツリー表示コンポーネント
│   └── todo_dashboard.py   # 今日のTodoダッシュボード
├── .env                    # ANTHROPIC_API_KEY を記述（gitignore対象）
├── .gitignore
├── requirements.txt
└── README.md
```

---

## ⚙️ 環境セットアップ

### requirements.txt（この内容で作成）

```
streamlit>=1.35.0
anthropic>=0.28.0
python-dotenv>=1.0.0
```

### .env（テンプレートのみ作成。APIキーはユーザーが記入）

```
ANTHROPIC_API_KEY=your_api_key_here
```

### .gitignore

```
.env
*.db
__pycache__/
.streamlit/
```

---

## 🗄️ データベース設計

### db/schema.py

以下のSQLiteテーブルを `edubreak.db` に作成する。

#### nodesテーブル（中核）

```sql
CREATE TABLE IF NOT EXISTS nodes (
    id          TEXT PRIMARY KEY,           -- UUID
    parent_id   TEXT,                       -- NULL = 大目標(Layer 0)
    user_id     TEXT NOT NULL DEFAULT 'local_user',
    title       TEXT NOT NULL,
    layer       INTEGER NOT NULL,           -- 0〜4
    status      TEXT NOT NULL DEFAULT 'pending',  -- pending/done/skip
    kpi         TEXT,                       -- 定量的完了基準
    due_date    TEXT,                       -- ISO8601 DATE
    estimated_min INTEGER,                  -- 所要時間（分）
    created_at  TEXT NOT NULL,
    completed_at TEXT,
    FOREIGN KEY (parent_id) REFERENCES nodes(id)
);
```

#### chat_logsテーブル

```sql
CREATE TABLE IF NOT EXISTS chat_logs (
    id          TEXT PRIMARY KEY,
    node_id     TEXT NOT NULL,
    role        TEXT NOT NULL,              -- user/assistant
    content     TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    FOREIGN KEY (node_id) REFERENCES nodes(id)
);
```

#### 初期化関数

```python
def init_db():
    """アプリ起動時に必ず呼ぶ。テーブルが存在しなければ作成。"""
```

### db/crud.py に実装する関数

```python
def create_node(title, layer, parent_id=None, kpi=None, due_date=None, estimated_min=None) -> str:
    """ノード作成。生成したUUIDを返す。"""

def get_children(parent_id: str) -> list[dict]:
    """指定parent_idの子ノード一覧を返す。"""

def get_all_roots() -> list[dict]:
    """parent_id IS NULL のノード（大目標）一覧を返す。"""

def get_todays_todos() -> list[dict]:
    """layer=4 かつ status='pending' かつ due_date<=today のノードを返す。"""

def update_status(node_id: str, status: str):
    """status を pending/done/skip に更新。doneの場合はcompleted_atも記録。"""

def save_chat_log(node_id: str, role: str, content: str):
    """AI対話ログを保存。"""

def get_chat_logs(node_id: str, limit: int = 5) -> list[dict]:
    """指定ノードの直近limit件の対話ログを返す。"""

def get_tree(root_id: str) -> dict:
    """再帰的にツリー全体をdict形式で返す。children キーに子ノードリストを持つ。"""
```

---

## 🤖 AI設計

### ai/discovery.py — 発見モード

#### System Prompt（この内容を使う）

```python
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
```

#### 実装する関数

```python
def chat_discovery(goal_text: str, chat_history: list[dict]) -> tuple[str, bool]:
    """
    発見モードの対話を1ターン進める。
    
    Args:
        goal_text: 生徒が入力した大目標テキスト
        chat_history: [{"role": "user"/"assistant", "content": "..."}] の履歴
    
    Returns:
        (AIの返答テキスト, 発見フェーズ完了かどうかのbool)
    
    Notes:
        - [DISCOVERY_COMPLETE] タグが含まれていたら True を返す
        - モデル: claude-sonnet-4-20250514
        - max_tokens: 500
    """
```

### ai/breakdown.py — タスク分解

#### System Prompt（この内容を使う）

```python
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
```

#### 実装する関数

```python
def generate_task_tree(goal_text: str, discovery_summary: str) -> list[dict]:
    """
    発見モードで確定した目標情報をもとにタスクツリーを生成する。
    
    Args:
        goal_text: 大目標テキスト
        discovery_summary: 発見モードの対話から得られた完了基準・制約条件のサマリー
    
    Returns:
        BREAKDOWN_SYSTEM_PROMPTで定義したJSON構造のdictリスト
        JSONパースエラー時は空リストを返す（エラーはStreamlit上で表示）
    
    Notes:
        - モデル: claude-sonnet-4-20250514
        - max_tokens: 2000
        - レスポンスからJSONブロック（```json ... ```）が含まれる場合は除去してパース
    """

def save_tree_to_db(root_node_id: str, tree: list[dict]):
    """
    generate_task_treeの戻り値をDBに再帰的に保存する。
    
    Args:
        root_node_id: 大目標（Layer 0）のnode id
        tree: generate_task_treeの戻り値
    """
```

---

## 🖥️ UI実装

### app.py — メイン画面構成

#### ページ設定

```python
st.set_page_config(
    page_title="EduBreak AI",
    page_icon="🎯",
    layout="wide"
)
```

#### サイドバー

- 「📋 今日のTodo」ボタン（デフォルト表示）
- 「🌱 新しい目標を立てる」ボタン
- 既存の大目標リスト（クリックで詳細表示）

#### メイン画面 — 3つのビュー

**View 1: 新規目標入力**

```
タイトル: 🎯 どんな夢・目標がある？
入力欄: テキストエリア（placeholder="例：全国高校生映像コンテストで最優秀賞を獲る"）
ボタン: 「目標を登録してAIと話す」
```

**View 2: 発見モード（AIヒアリング）**

```
タイトル: 💬 AIと目標を具体化しよう
上部: 大目標テキストをカードで表示
チャット表示: メッセージのやりとりをbubble形式で表示（user=右寄せ, assistant=左寄せ）
入力欄: st.chat_input
状態管理: st.session_state["discovery_history"] にリストで保持
完了検知: is_complete=True になったら自動でView 3へ遷移
```

**View 3: タスクツリー + Todoダッシュボード**

```
左カラム（2/3幅）: タスクツリー表示（components/tree_view.py）
右カラム（1/3幅）: 今日のTodoダッシュボード（components/todo_dashboard.py）
```

### components/tree_view.py

```python
def render_tree(node: dict, depth: int = 0):
    """
    再帰的にタスクツリーをインデント表示する。
    
    表示ルール:
    - Layer 0: 🎯 タイトル（大見出し）
    - Layer 1: ✅ KPI（サブ見出し）
    - Layer 2: 📁 フェーズ名（expander）
    - Layer 3: 📌 アクション名（expander内リスト）
    - Layer 4: ☐/☑ Todo（チェックボックス、クリックでstatus更新）
    
    完了済み(status=done)はグレーアウト・取り消し線で表示。
    """
```

### components/todo_dashboard.py

```python
def render_today_todos():
    """
    今日のTodo（Layer 4, status=pending, due_date<=today）を一覧表示。
    
    各Todo行の表示:
    - チェックボックス（✅ → status=done に更新）
    - タスクタイトル
    - 所要時間バッジ（estimated_min分）
    - 「スキップ」ボタン（→ status=skip）
    
    全Todo完了時: 「🎉 今日のTodo、全部終わった！」メッセージを表示。
    Todoが0件時: 「今日やることはまだ登録されていません」を表示。
    """
```

---

## 🔗 状態管理（st.session_state）

```python
# アプリ全体で使うsession_stateのキー一覧（初期化はapp.pyのトップで行う）

st.session_state.setdefault("current_view", "today_todos")
# 値: "new_goal" | "discovery" | "tree_view" | "today_todos"

st.session_state.setdefault("active_root_id", None)
# 現在選択中の大目標ノードID

st.session_state.setdefault("discovery_history", [])
# [{"role": "user"/"assistant", "content": "..."}]

st.session_state.setdefault("discovery_node_id", None)
# 発見モード中のノードID
```

---

## 🧪 動作確認シナリオ（完成後にテストする）

### シナリオ1: 映像コンテスト目標

1. 「新しい目標を立てる」を押す
2. 「全国高校生映像コンテストで最優秀賞を獲る」を入力
3. AIのヒアリングに答える（期限、定義、リソースなど）
4. タスクツリーが生成・表示される
5. 今日のTodoに「ロケ地候補を3箇所Googleマップでピンを立てる」等が表示される
6. チェックを入れてdone状態になることを確認
7. アプリを再起動してもデータが残っていることを確認（SQLite永続化）

### シナリオ2: ITパスポート目標

1. 「ITパスポートを夏休み前に合格する」を入力
2. AIヒアリング → ツリー生成
3. 今日のTodoが「学習範囲を読む」系タスクになることを確認

---

## 🚫 実装しないこと（Phase 1スコープ外）

- 認証機能 → Phase 1は `user_id = "local_user"` 固定。Phase 2で簡易パスワード認証、Phase 3でMicrosoft Azure AD認証に段階移行
- 教員ダッシュボード
- 「AIと一緒に実行」チャット（実行モード）
- PostgreSQL移行
- クラウドデプロイ
- 振り返りレポート
- 停滞アラート

---

## 🐛 エラーハンドリング方針

| ケース | 対応 |
|--------|------|
| Claude APIエラー | `st.error("AIとの通信に失敗しました。少し待ってから再試行してください。")` |
| JSONパースエラー | `st.warning("タスク生成に失敗しました。もう一度試してください。")` + ログ出力 |
| DB接続エラー | アプリ起動時に `st.stop()` で停止 + エラー詳細表示 |
| APIキー未設定 | 起動時チェック → `st.error("`.env`にANTHROPIC_API_KEYを設定してください")` |

---

## 🔐 認証：3段階移行戦略

| フェーズ | 対象 | 認証方式 | 理由 |
|----------|------|----------|------|
| Phase 1 | にいなさん1人 | 認証なし（`local_user`固定） | 最速MVP |
| Phase 2 | 映像クリエイター部10名 | **Streamlit簡易パスワード認証** | 管理者不要・即日導入可能 |
| Phase 3 | 全校展開 | **Microsoft Azure AD（MSAL）** | ICT担当を巻き込んで正式対応 |

---

## 🔑 Phase 2：Streamlit簡易パスワード認証

> Azure AD管理者権限不要。にいなさん1人で即日実装できる。

### 仕組み

Streamlit標準の `st.secrets` 機能を使う。パスワードをコードに書かず、設定ファイルで管理。

### プロジェクト構造への追加

```
edubreak_ai/
├── .streamlit/
│   └── secrets.toml        # ← 追加（gitignore対象）
├── auth/
│   ├── __init__.py
│   └── simple_auth.py      # ← 追加
```

### .streamlit/secrets.toml（テンプレート。実際のパスワードはにいなさんが設定）

```toml
[auth]
# 生徒用共通パスワード（パイロット期間中はクラスで共有）
student_password = "jouto_student_2026"

# 教員用パスワード（にいなさんのみ使用）
teacher_password = "jouto_teacher_2026"

# 登録済みユーザー（name = 表示名, role = student/teacher）
[users.user001]
name = "生徒A"
role = "student"

[users.user002]
name = "生徒B"
role = "student"

[users.teacher001]
name = "にいな先生"
role = "teacher"
```

### auth/simple_auth.py

```python
import streamlit as st
import hashlib


def _hash(password: str) -> str:
    """パスワードをSHA-256ハッシュ化して返す。"""
    return hashlib.sha256(password.encode()).hexdigest()


def render_login() -> None:
    """
    ログイン画面を表示する。
    認証成功時は st.session_state["user_info"] にユーザー情報を保存して st.rerun()。
    
    表示内容：
      - タイトル: 🎯 EduBreak AI
      - サブタイトル: 〜 生徒が自走する学びの仕組みを、AIで実装する 〜
      - ユーザーIDの入力欄（例: user001）
      - パスワード入力欄（type="password"）
      - 「ログイン」ボタン
      - フッター: 城東高校 映像クリエイター部パイロット版
    
    認証ロジック：
      1. secrets.toml の [users.{user_id}] にユーザーが存在するか確認
      2. roleに対応するパスワード（student_password / teacher_password）と照合
      3. 一致したら session_state["user_info"] に以下を保存：
         {"id": user_id, "display_name": name, "role": role}
      4. 失敗時は st.error("ユーザーIDまたはパスワードが違います") を表示
    """


def check_auth() -> dict:
    """
    認証状態を確認する。app.py の先頭で必ず呼ぶ。
    
    Returns:
        認証済みの場合: user_info dict
        未認証の場合: render_login() を呼んで st.stop()
    """
    if "user_info" not in st.session_state:
        render_login()
        st.stop()
    return st.session_state["user_info"]


def logout() -> None:
    """
    ログアウト処理。session_state を全クリアして再ログイン画面へ。
    サイドバーの「ログアウト」ボタンに紐付ける。
    """
    st.session_state.clear()
    st.rerun()
```

### app.py への組み込み（先頭に追加）

```python
from auth.simple_auth import check_auth, logout

# 認証チェック（未ログインならログイン画面を表示してstop）
user = check_auth()

# サイドバーにユーザー情報とログアウトボタンを追加
with st.sidebar:
    st.caption(f"👤 {user['display_name']}（{user['role']}）")
    if st.button("ログアウト"):
        logout()
```

### .gitignore への追記

```
.streamlit/secrets.toml    # パスワードをGitにコミットしない
```

### Phase 2の完了基準

- [ ] ユーザーIDとパスワードでログインできる
- [ ] 生徒アカウントでログインするとTodoダッシュボードが表示される
- [ ] ロールが `teacher` のアカウントではサイドバーに「生徒一覧（準備中）」が表示される
- [ ] ログアウトボタンでセッションがクリアされる
- [ ] secrets.toml が `.gitignore` に含まれている

---

## 🏢 Phase 3：Microsoft Azure AD認証（全校展開時）

> **ICT担当または学校システム管理会社の協力が必要。**  
> Phase 2で成功事例を作り、管理職・ICT担当への説明材料としてこの仕様書を活用すること。

### 管理者に依頼する作業（にいなさんはやらない）

```
依頼先：学校のMicrosoft 365管理者（ICT担当 or 管理会社）

依頼内容：
1. Azure AD（Entra ID）でアプリを新規登録してください
   - アプリ名: EduBreak AI
   - サポートされるアカウント: この組織ディレクトリのみ（シングルテナント）
   - リダイレクトURI: https://（本番デプロイURL）/

2. 以下の3つの値を教えてください：
   - アプリケーション（クライアント）ID
   - ディレクトリ（テナント）ID
   - クライアントシークレット（新規発行）

3. 生徒グループと教員グループをAzure ADで作成してください
   （グループIDをrole判定に使います）
```

### にいなさんが行う作業（管理者から値をもらった後）

`.env` に以下を追記：

```
AZURE_CLIENT_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
AZURE_TENANT_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
AZURE_CLIENT_SECRET=your_client_secret_here
AZURE_REDIRECT_URI=https://your-app-url.com/
```

### requirements.txt への追記

```
msal>=1.28.0
```

### auth/microsoft.py（新規作成）

```python
import msal, os, requests
from dotenv import load_dotenv

load_dotenv()

CLIENT_ID     = os.getenv("AZURE_CLIENT_ID")
TENANT_ID     = os.getenv("AZURE_TENANT_ID")
CLIENT_SECRET = os.getenv("AZURE_CLIENT_SECRET")
REDIRECT_URI  = os.getenv("AZURE_REDIRECT_URI")
AUTHORITY     = f"https://login.microsoftonline.com/{TENANT_ID}"
SCOPES        = ["User.Read"]


def get_auth_url() -> str:
    """MicrosoftログインページのURLを返す。"""

def acquire_token_by_code(auth_code: str) -> dict:
    """
    認証コードをアクセストークンに交換する。
    Returns: {"access_token": "...", "id_token_claims": {...}} / 失敗時は {}
    """

def get_user_info(access_token: str) -> dict:
    """
    Microsoft Graph API から以下を取得して返す：
    {
        "id": "Azure AD Object ID",
        "display_name": "山田太郎",
        "email": "yamada@school.ed.jp",
        "role": "student" | "teacher"  # Azure ADグループで判定
    }
    """
```

### Phase 2 → Phase 3 の移行手順

```
1. auth/simple_auth.py の check_auth() を auth/microsoft.py の check_auth() に差し替える
2. app.py の import 行を1行変更するだけで完了
3. usersテーブルのidカラムをAzure AD Object IDに移行（マイグレーションスクリプト作成）
4. secrets.toml は削除（Azure ADが全ユーザー管理を担う）
```

> **設計方針**：Phase 2の `user_info` dictの構造（id / display_name / role）は  
> Phase 3でも同一にすること。app.py 側のコードを一切変更せずに認証だけ差し替えられる。

---

## 📦 最初に実行するコマンド

```bash
# プロジェクトフォルダ作成
mkdir edubreak_ai && cd edubreak_ai

# 仮想環境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 依存パッケージ
pip install -r requirements.txt

# 起動
streamlit run app.py
```

---

## 💡 Claude Codeへの補足指示

- **コーディングスタイル**: 型ヒント必須、docstring必須（Google形式）
- **日本語**: UI上のすべてのテキストは日本語
- **定数**: ハードコードせず `config.py` または `ai/*.py` 内の定数で管理
- **モデル名**: 必ず `claude-sonnet-4-20250514` を使う
- **APIクライアント**: `anthropic.Anthropic()` をシングルトンで管理（毎回生成しない）
- **コミット粒度**: DB層 → AI層 → UI層の順で実装し、各層完成時点で動作確認できる状態にする

---

*EduBreak AI — 第一歩は、もう踏み出している。*  
*NO LIMIT — 生徒の学びに限界はない。*
