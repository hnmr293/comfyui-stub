import unittest
import asyncio
import json
from unittest.mock import AsyncMock, MagicMock

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))

from src.mcp.protocol import (
    JsonRpcRequest, JsonRpcResponse, JsonRpcErrorCode,
    MCPProtocolHandler, StdioTransport
)


class TestJsonRpcStructures(unittest.TestCase):
    def test_json_rpc_request(self):
        req = JsonRpcRequest(
            jsonrpc="2.0",
            method="test_method",
            params={"key": "value"},
            id=1
        )
        self.assertEqual(req.jsonrpc, "2.0")
        self.assertEqual(req.method, "test_method")
        self.assertEqual(req.params, {"key": "value"})
        self.assertEqual(req.id, 1)
    
    def test_json_rpc_response_success(self):
        resp = JsonRpcResponse(
            result={"success": True},
            id=1
        )
        resp_dict = resp.to_dict()
        self.assertEqual(resp_dict["jsonrpc"], "2.0")
        self.assertEqual(resp_dict["result"], {"success": True})
        self.assertEqual(resp_dict["id"], 1)
        self.assertNotIn("error", resp_dict)
    
    def test_json_rpc_response_error(self):
        resp = JsonRpcResponse(
            error={
                "code": JsonRpcErrorCode.METHOD_NOT_FOUND,
                "message": "Method not found"
            },
            id=1
        )
        resp_dict = resp.to_dict()
        self.assertEqual(resp_dict["jsonrpc"], "2.0")
        self.assertEqual(resp_dict["error"]["code"], -32601)
        self.assertEqual(resp_dict["id"], 1)
        self.assertNotIn("result", resp_dict)


class TestMCPProtocolHandler(unittest.TestCase):
    def setUp(self):
        self.handler = MCPProtocolHandler()
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
    
    def tearDown(self):
        self.loop.close()
    
    def test_register_handler(self):
        async def test_handler(params):
            return {"result": "ok"}
        
        self.handler.register_handler("test_method", test_handler)
        self.assertIn("test_method", self.handler.handlers)
    
    def test_handle_request_parse_error(self):
        response = self.loop.run_until_complete(
            self.handler.handle_request("invalid json")
        )
        resp_dict = json.loads(response)
        self.assertEqual(resp_dict["error"]["code"], JsonRpcErrorCode.PARSE_ERROR)
    
    def test_handle_request_invalid_request(self):
        response = self.loop.run_until_complete(
            self.handler.handle_request("[]")  # Array instead of object
        )
        resp_dict = json.loads(response)
        self.assertEqual(resp_dict["error"]["code"], JsonRpcErrorCode.INVALID_REQUEST)
    
    def test_handle_request_wrong_version(self):
        request = {
            "jsonrpc": "1.0",  # Wrong version
            "method": "test",
            "params": {},
            "id": 1
        }
        response = self.loop.run_until_complete(
            self.handler.handle_request(json.dumps(request))
        )
        resp_dict = json.loads(response)
        self.assertEqual(resp_dict["error"]["code"], JsonRpcErrorCode.INVALID_REQUEST)
    
    def test_handle_request_method_not_found(self):
        request = {
            "jsonrpc": "2.0",
            "method": "unknown_method",
            "params": {},
            "id": 1
        }
        response = self.loop.run_until_complete(
            self.handler.handle_request(json.dumps(request))
        )
        resp_dict = json.loads(response)
        self.assertEqual(resp_dict["error"]["code"], JsonRpcErrorCode.METHOD_NOT_FOUND)
    
    def test_handle_request_success(self):
        async def test_handler(params):
            return {"echo": params.get("message")}
        
        self.handler.register_handler("echo", test_handler)
        
        request = {
            "jsonrpc": "2.0",
            "method": "echo",
            "params": {"message": "hello"},
            "id": 1
        }
        response = self.loop.run_until_complete(
            self.handler.handle_request(json.dumps(request))
        )
        resp_dict = json.loads(response)
        self.assertEqual(resp_dict["result"]["echo"], "hello")
        self.assertEqual(resp_dict["id"], 1)
    
    def test_handle_request_handler_error(self):
        async def error_handler(params):
            raise ValueError("Test error")
        
        self.handler.register_handler("error", error_handler)
        
        request = {
            "jsonrpc": "2.0",
            "method": "error",
            "params": {},
            "id": 1
        }
        response = self.loop.run_until_complete(
            self.handler.handle_request(json.dumps(request))
        )
        resp_dict = json.loads(response)
        self.assertEqual(resp_dict["error"]["code"], JsonRpcErrorCode.INTERNAL_ERROR)
        self.assertIn("Test error", resp_dict["error"]["data"]["details"])


class TestStdioTransport(unittest.TestCase):
    def setUp(self):
        self.handler = MCPProtocolHandler()
        self.transport = StdioTransport(self.handler)
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
    
    def tearDown(self):
        self.loop.close()
    
    def test_init(self):
        self.assertEqual(self.transport.handler, self.handler)
        self.assertIsNone(self.transport.reader)
        self.assertIsNone(self.transport.writer)


if __name__ == '__main__':
    unittest.main()