import json
import sys
import asyncio
from typing import Any, Dict, Optional, Callable, Awaitable
from dataclasses import dataclass
from enum import IntEnum


class JsonRpcErrorCode(IntEnum):
    PARSE_ERROR = -32700
    INVALID_REQUEST = -32600
    METHOD_NOT_FOUND = -32601
    INVALID_PARAMS = -32602
    INTERNAL_ERROR = -32603


@dataclass
class JsonRpcRequest:
    jsonrpc: str
    method: str
    params: Dict[str, Any]
    id: Optional[Any] = None


@dataclass
class JsonRpcResponse:
    jsonrpc: str = "2.0"
    result: Optional[Any] = None
    error: Optional[Dict[str, Any]] = None
    id: Optional[Any] = None

    def to_dict(self) -> Dict[str, Any]:
        response = {"jsonrpc": self.jsonrpc}
        if self.id is not None:
            response["id"] = self.id
        if self.error is not None:
            response["error"] = self.error
        else:
            response["result"] = self.result
        return response


class MCPProtocolHandler:
    def __init__(self):
        self.handlers: Dict[str, Callable[[Dict[str, Any]], Awaitable[Any]]] = {}
        
    def register_handler(self, method: str, handler: Callable[[Dict[str, Any]], Awaitable[Any]]):
        self.handlers[method] = handler
    
    async def handle_request(self, request_data: str) -> str:
        try:
            data = json.loads(request_data)
        except json.JSONDecodeError:
            return json.dumps(JsonRpcResponse(
                error={
                    "code": JsonRpcErrorCode.PARSE_ERROR,
                    "message": "Parse error",
                    "data": {"details": "Invalid JSON format"}
                }
            ).to_dict())
        
        if not isinstance(data, dict):
            return json.dumps(JsonRpcResponse(
                error={
                    "code": JsonRpcErrorCode.INVALID_REQUEST,
                    "message": "Invalid Request",
                    "data": {"details": "Request must be a JSON object"}
                }
            ).to_dict())
        
        try:
            request = JsonRpcRequest(
                jsonrpc=data.get("jsonrpc", ""),
                method=data.get("method", ""),
                params=data.get("params", {}),
                id=data.get("id")
            )
        except Exception as e:
            return json.dumps(JsonRpcResponse(
                error={
                    "code": JsonRpcErrorCode.INVALID_REQUEST,
                    "message": "Invalid Request",
                    "data": {"details": str(e)}
                },
                id=data.get("id")
            ).to_dict())
        
        if request.jsonrpc != "2.0":
            return json.dumps(JsonRpcResponse(
                error={
                    "code": JsonRpcErrorCode.INVALID_REQUEST,
                    "message": "Invalid Request",
                    "data": {"details": "JSON-RPC version must be 2.0"}
                },
                id=request.id
            ).to_dict())
        
        if request.method not in self.handlers:
            return json.dumps(JsonRpcResponse(
                error={
                    "code": JsonRpcErrorCode.METHOD_NOT_FOUND,
                    "message": "Method not found",
                    "data": {"details": f"Unknown method: {request.method}"}
                },
                id=request.id
            ).to_dict())
        
        try:
            handler = self.handlers[request.method]
            result = await handler(request.params)
            return json.dumps(JsonRpcResponse(
                result=result,
                id=request.id
            ).to_dict())
        except Exception as e:
            import traceback
            return json.dumps(JsonRpcResponse(
                error={
                    "code": JsonRpcErrorCode.INTERNAL_ERROR,
                    "message": "Internal error",
                    "data": {
                        "details": str(e),
                        "traceback": traceback.format_exc() if sys.stderr.isatty() else None
                    }
                },
                id=request.id
            ).to_dict())


class StdioTransport:
    def __init__(self, handler: MCPProtocolHandler):
        self.handler = handler
        self.reader = None
        self.writer = None
        
    async def start(self):
        loop = asyncio.get_event_loop()
        self.reader = asyncio.StreamReader()
        reader_protocol = asyncio.StreamReaderProtocol(self.reader)
        await loop.connect_read_pipe(lambda: reader_protocol, sys.stdin)
        
        writer_transport, writer_protocol = await loop.connect_write_pipe(
            asyncio.streams.FlowControlMixin, sys.stdout
        )
        self.writer = asyncio.StreamWriter(writer_transport, writer_protocol, self.reader, loop)
        
        await self._read_loop()
    
    async def _read_loop(self):
        while True:
            try:
                headers = {}
                while True:
                    line = await self.reader.readline()
                    if not line:
                        return
                    
                    line = line.decode('utf-8').strip()
                    if not line:
                        break
                    
                    if ':' in line:
                        key, value = line.split(':', 1)
                        headers[key.strip()] = value.strip()
                
                content_length = headers.get('Content-Length')
                if not content_length:
                    continue
                    
                content_length = int(content_length)
                content = await self.reader.readexactly(content_length)
                content = content.decode('utf-8')
                
                response = await self.handler.handle_request(content)
                response_bytes = response.encode('utf-8')
                
                header = f"Content-Length: {len(response_bytes)}\r\n\r\n"
                self.writer.write(header.encode('utf-8'))
                self.writer.write(response_bytes)
                await self.writer.drain()
                
            except asyncio.IncompleteReadError:
                break
            except Exception as e:
                sys.stderr.write(f"Error in read loop: {e}\n")
                sys.stderr.flush()