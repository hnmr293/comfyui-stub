# MCP Server Tests

このディレクトリには、ComfyUI-Stub MCPサーバーのテストスイートが含まれています。

## テストファイル

- `test_protocol.py` - JSON-RPC 2.0プロトコルハンドラーのテスト
- `test_workflow.py` - ワークフロー管理機能のテスト
- `test_tools.py` - MCPツール実装のテスト
- `test_server.py` - MCPサーバー統合テスト

## テストの実行

### すべてのテストを実行
```bash
cd test/mcp
python run_tests.py
```

### 個別のテストファイルを実行
```bash
python test_protocol.py
python test_workflow.py
```

## 注意事項

一部のテスト（`test_tools.py`、`test_server.py`）はComfyUIの実行環境内でのみ動作します。
これは、これらのテストがComfyUIの`nodes`モジュールに依存しているためです。

### ComfyUI環境でのテスト実行

ComfyUIが起動している環境で、以下のようにテストを実行できます：

```python
# ComfyUIのPython環境内で
import sys
sys.path.append('/path/to/comfyui-stub')
import unittest
from test.mcp import test_tools
unittest.main(module=test_tools)
```

## テストカバレッジ

現在のテストは以下の機能をカバーしています：

### プロトコル層 (test_protocol.py) ✅
- JSON-RPC 2.0 リクエスト/レスポンス処理
- エラーハンドリング
- メソッドハンドラー登録

### ワークフロー管理 (test_workflow.py) ✅
- ワークフロー作成/削除
- ノード追加/削除
- ノード間接続
- LRUキャッシュ
- TTL管理
- API形式への変換

### ツール実装 (test_tools.py)
- 各ツールの基本機能
- エラーケース
- 統合フロー

### サーバー統合 (test_server.py)
- 初期化処理
- ツール実行
- リソース提供
- エンドツーエンドフロー

## 今後の改善

1. モックを使用してComfyUI依存を排除
2. より詳細なエッジケースのテスト
3. パフォーマンステスト
4. 並行実行のテスト