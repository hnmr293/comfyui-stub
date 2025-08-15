# ComfyUI Workflow MCP Server 仕様書

## 概要

ComfyUI のワークフローをプログラム的に構築・操作するための MCP（Model Context Protocol）サーバーを実装する。HTTP over stdio プロトコルを使用し、リモート MCP サーバーとして動作する。

## 関連ファイル
計画: MCP_IMPLEMENTATION_PLAN.md
進捗: MCP_PROGRESS.md
詳細: MCP_PROGRESS_DETAILS.md

## エンドポイント

- **URL**: `/node-api-workflow/mcp`
- **プロトコル**: HTTP over stdio
- **形式**: JSON-RPC 2.0

## ツール一覧

すべてのツールのレスポンスは以下の形式で返される：

**成功時**:
```json
{
  "status": "ok",
  "content": {
    // ツール固有のレスポンス内容
  }
}
```

**エラー時**:
```json
{
  "status": "error",
  "content": "エラーメッセージ"
}
```

### 1. open - ワークフローの作成

空の新しいワークフローを作成し、そのUUIDを返す。

**パラメータ**:
```json
{
  "name": "open",
  "arguments": {}
}
```

**成功時のcontent**:
```json
{
  "workflow_id": "uuid-xxxx-xxxx-xxxx"
}
```

### 2. dump - ワークフローのエクスポート

指定されたワークフローをComfyUI API形式のJSON文字列として返す。

**パラメータ**:
```json
{
  "name": "dump",
  "arguments": {
    "workflow_id": "uuid-xxxx-xxxx-xxxx"
  }
}
```

**成功時のcontent**:
```json
{
  "workflow_json": "{\"1\": {\"class_type\": \"LoadImage\", ...}}"
}
```

### 3. add - ノードの追加

ワークフローに新しいノードを追加し、そのUUIDを返す。

**パラメータ**:
```json
{
  "name": "add",
  "arguments": {
    "workflow_id": "uuid-xxxx-xxxx-xxxx",
    "node_class": "EmptyLatentImage",
    "parameters": {
      "width": 512,
      "height": 512,
      "batch_size": 1
    }
  }
}
```

**成功時のcontent**:
```json
{
  "node_id": "uuid-yyyy-yyyy-yyyy",
  "node": {
    ...
  }
}
```

### 4. remove - ノードの削除

指定されたノードをワークフローから削除する。

**パラメータ**:
```json
{
  "name": "remove",
  "arguments": {
    "workflow_id": "uuid-xxxx-xxxx-xxxx",
    "node_id": "uuid-yyyy-yyyy-yyyy"
  }
}
```

**成功時のcontent**:
```json
{}
```

### 5. node_info - ノード情報の取得

指定されたノードの詳細情報を返す。

**パラメータ**:
```json
{
  "name": "node_info",
  "arguments": {
    "workflow_id": "uuid-xxxx-xxxx-xxxx",
    "node_id": "uuid-yyyy-yyyy-yyyy"
  }
}
```

**成功時のcontent**:
```json
{
  "node_id": "uuid-yyyy-yyyy-yyyy",
  "class_type": "EmptyLatentImage",
  "parameters": {
    "width": 512,
    "height": 512,
    "batch_size": 1
  },
  "inputs": [
    {"index": 0, "name": "width", "type": "INT", "connected": false},
    {"index": 1, "name": "height", "type": "INT", "connected": false},
    {"index": 2, "name": "batch_size", "type": "INT", "connected": false}
  ],
  "outputs": [
    {"index": 0, "name": "LATENT", "type": "LATENT", "connected": false}
  ]
}
```

### 6. connect - ノード間の接続

2つのノード間にエッジを作成する。

**パラメータ**:
```json
{
  "name": "connect",
  "arguments": {
    "workflow_id": "uuid-xxxx-xxxx-xxxx",
    "source_node_id": "uuid-yyyy-yyyy-yyyy",
    "source_output_index": 0,
    "target_node_id": "uuid-zzzz-zzzz-zzzz",
    "target_input_index": 0
  }
}
```

**成功時のcontent**:
```json
{}
```

### 7. validate - ワークフローの検証

ワークフローの整合性を検証し、エラーや警告を返す。

**パラメータ**:
```json
{
  "name": "validate",
  "arguments": {
    "workflow_id": "uuid-xxxx-xxxx-xxxx"
  }
}
```

**成功時のcontent**:
```json
{
  "valid": true,
  "errors": [],
  "warnings": []
}
```

検証エラーがある場合のcontent:
```json
{
  "valid": false,
  "errors": [
    {
      "node_id": "uuid-yyyy-yyyy-yyyy",
      "message": "Required input 'vae' is not connected"
    }
  ],
  "warnings": []
}
```

### 8. search_node - ノードの検索

ノード名で検索し、該当するノードタイプのリストを返す。

**パラメータ**:
```json
{
  "name": "search_node",
  "arguments": {
    "query": "image",
    "limit": 10
  }
}
```

**成功時のcontent**:
```json
{
  "result": [
    {
      "EmptyLatentImage": {
        "input": {
          "required": {
            "width": ["INT", {"default": 512, "min": 16, "max": 4096, "step": 8}],
            "height": ["INT", {"default": 512, "min": 16, "max": 4096, "step": 8}],
            "batch_size": ["INT", {"default": 1, "min": 1, "max": 4096}]
          }
        },
        "output": ["LATENT"],
        "output_is_list": [false],
        "output_name": ["LATENT"],
        "name": "Empty Latent Image",
        "display_name": "Empty Latent Image",
        "description": "Create a blank latent image",
        "python_module": "custom_nodes.comfyui_nodes",
        "category": "latent",
        "output_node": false
      }
    }
  ]
}
```

## Resources

### node_types

利用可能なすべてのノードタイプの情報をMarkdown形式で提供する。

**形式**:
```markdown
# ComfyUI Node Types

## Category: loaders

### CheckpointLoaderSimple
Load a checkpoint model.

**Inputs:**
- 0: ckpt_name (COMBO[STRING]) - Name of the checkpoint to load

**Outputs:**
- 0: MODEL - The loaded model
- 1: CLIP - The CLIP model
- 2: VAE - The VAE model

### VAELoader
Load a VAE model.

**Inputs:**
- 0: vae_name (COMBO[STRING]) - Name of the VAE to load

**Outputs:**
- 0: VAE - The loaded VAE model

## Category: conditioning

### CLIPTextEncode
Encode a text prompt using CLIP.

**Inputs:**
- 0: text (STRING) - The text to encode
- 1: clip (CLIP) - The CLIP model to use

**Outputs:**
- 0: CONDITIONING - The encoded conditioning

...
```

## エラーハンドリング

MCPプロトコルレベルのエラー（JSON-RPC 2.0エラー）は以下の形式で返される:

```json
{
  "error": {
    "code": -32602,
    "message": "Invalid params",
    "data": {
      "details": "Invalid JSON format"
    }
  }
}
```

### エラーコード

- `-32600`: Invalid Request
- `-32601`: Method not found
- `-32602`: Invalid params
- `-32603`: Internal error

ツール実行時のエラーは、通常のレスポンスとして `{"status": "error", "content": "エラーメッセージ"}` の形式で返される。

## 実装上の注意事項

1. **UUID の管理**
   - ワークフローとノードには一意のUUIDを割り当てる
   - UUIDは作成時に生成し、セッション中は保持される
   - メモリ内でワークフローの状態を管理する

2. **型の検証**
   - ノード間の接続時に入出力の型の互換性を検証する
   - ComfyUI の型システムに準拠する

3. **スレッドセーフティ**
   - 複数のリクエストが同時に処理される可能性を考慮する
   - ワークフローの状態へのアクセスは適切に同期する

4. **リソースの制限**
   - 同時に保持できるワークフローの数に上限を設ける
   - 長時間アクセスされないワークフローは自動的に削除する

## 今後の拡張

- ワークフローの保存・読み込み機能
- ノードのグループ化機能
- カスタムノードのサポート
- リアルタイム実行状態の監視