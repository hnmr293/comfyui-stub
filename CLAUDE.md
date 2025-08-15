# ComfyUI-Stub 開発ガイド

このドキュメントは、ComfyUI-Stub プロジェクトの開発を効率的に進めるための情報をまとめたものです。

## プロジェクト概要

ComfyUI-Stub は、ComfyUI のワークフローをプログラム的に構築するための型安全な API を提供する カスタムノードです。Python のスタブファイルと JSON Schema を生成することで、IDE の補完機能を活用しながら開発できるようにします。

## プロジェクト構造

```
comfyui-stub/
├── __init__.py          # エントリーポイント、API エンドポイントの定義
├── src/
│   ├── defn.py         # ノード定義の収集
│   ├── gen_stub.py     # Python スタブファイルの生成
│   ├── make_json.py    # JSON Schema の生成
│   ├── stub_base.py    # スタブファイルの基底クラス
│   └── mcp/            # MCPサーバー関連
│       ├── __init__.py
│       ├── protocol.py # プロトコルハンドラー
│       ├── workflow.py # ワークフロー管理
│       ├── tools.py    # ツール実装
│       └── server.py   # MCPサーバー本体
├── test/               # テストファイル
│   └── mcp/            # MCPテスト
├── schemas/            # JSON Schema のサンプル
└── images/             # ドキュメント用の画像
```

## 主要なコンポーネント

### 1. API エンドポイント (__init__.py)
- `/node-api-stub`: Python スタブファイルを生成
- `/node-api-schema`: JSON Schema を生成
- `/node-api-workflow/mcp`: ワークフローを構築するためのMCPサーバー (MCP_SERVER_SPEC.md を参照)

### 2. ノード定義の収集 (defn.py)
- ComfyUI の `NODE_CLASS_MAPPINGS` からノード情報を収集
- 各ノードの入出力の型情報を抽出

### 3. スタブ生成 (gen_stub.py)
- 収集したノード定義から型付きの Python クラスを生成
- 各ノードの入出力に対して適切な型アノテーションを付与

### 4. 基底クラス (stub_base.py)
- `Workflow` クラス: ワークフローの構築と実行
- `ComfyInput`/`ComfyOutput`: 入出力の型安全な表現
- `ComfyTypes`: ComfyUI で使用される型の定義

## 開発時の注意点

### 依存関係
- `aiohttp`: Web サーバー機能（ComfyUI に含まれる）
- `server`: ComfyUI のサーバーモジュール
- `nodes`: ComfyUI のノード定義

### テスト実行
```bash
python test.py
```

### コーディング規約
- 型アノテーションを必ず使用する
- dataclass を活用してデータ構造を定義
- エラーハンドリングを適切に行う

## よくある開発タスク

### 新しいノードタイプへの対応
1. `defn.py` でノード情報の収集ロジックを確認
2. `gen_stub.py` でスタブ生成ロジックを更新
3. `test/` にテストケースを追加

### スタブファイルの改善
1. `stub_base.py` の基底クラスを修正
2. `gen_stub.py` で生成されるコードを調整
3. 生成されたスタブファイルの型チェックを確認

### JSON Schema の拡張
1. `make_json.py` でスキーマ生成ロジックを更新
2. `schemas/` にサンプルを追加
3. エディタでの補完が正しく動作することを確認

## デバッグ方法

### スタブファイルの生成確認
```python
import requests
res = requests.get('http://127.0.0.1:8188/node-api-stub')
with open('debug_nodes.py', 'w') as f:
    f.write(res.text)
```

### JSON Schema の確認
```python
import requests
import json
res = requests.get('http://127.0.0.1:8188/node-api-schema')
with open('debug_schema.json', 'w') as f:
    json.dump(res.json(), f, indent=2)
```

## 今後の改善案

1. より多くのノードタイプへの対応
2. カスタムノードの自動検出と対応
3. ワークフローの可視化機能
4. エラーメッセージの改善
5. パフォーマンスの最適化

## リリース前のチェックリスト

- [ ] すべてのテストが通過すること
- [ ] 生成されるスタブファイルに構文エラーがないこと
- [ ] JSON Schema が有効であること
- [ ] README の更新
- [ ] バージョン番号の更新（pyproject.toml）