# EduBreak AI 🎯

> 生徒が「大きな夢・目標」を入力すると、AIとの対話を経て「今日やるべきTodo」まで自動分解されるStreamlitアプリ

## セットアップ

```bash
# 仮想環境を作成・有効化
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 依存パッケージをインストール
pip install -r requirements.txt

# .envファイルを作成してAPIキーを設定
cp .env.example .env
# .envを開いてANTHROPIC_API_KEYにAPIキーを入力

# アプリを起動
streamlit run app.py
```

## フェーズ

| フェーズ | 対象 | 認証方式 | 状態 |
|---------|------|----------|------|
| Phase 1 | 1人（ローカル） | 認証なし | 🚧 開発中 |
| Phase 2 | 映像クリエイター部10名 | 簡易パスワード認証 | 未着手 |
| Phase 3 | 全校展開 | Microsoft Azure AD | 未着手 |

## プロジェクト構造

```
edubreak_ai/
├── app.py              # Streamlitメインエントリ
├── db/                 # データベース層（SQLite）
├── ai/                 # AI対話・タスク分解ロジック
└── components/         # UIコンポーネント
```

---
*NO LIMIT — 生徒の学びに限界はない。*
