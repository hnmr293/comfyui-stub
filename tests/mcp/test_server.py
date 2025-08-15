import unittest
import asyncio
import json
from unittest.mock import MagicMock, patch, AsyncMock

import sys
import os

# Add paths for testing
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))
# Add ComfyUI path if available
comfyui_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../../'))
if os.path.exists(comfyui_path):
    sys.path.insert(0, comfyui_path)

# Mock the nodes module before importing
sys.modules['nodes'] = MagicMock(NODE_CLASS_MAPPINGS={})

from src.mcp.server import MCPServer


class TestMCPServer(unittest.TestCase):
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        
        # Patch collect_defns
        patcher = patch('src.mcp.tools.collect_defns')
        self.mock_collect_defns = patcher.start()
        self.mock_collect_defns.return_value = {}
        self.addCleanup(patcher.stop)
        
        self.server = MCPServer()
    
    def tearDown(self):
        self.loop.close()
    
    def test_server_initialization(self):
        self.assertIsNotNone(self.server.workflow_manager)
        self.assertIsNotNone(self.server.tools)
        self.assertIsNotNone(self.server.protocol_handler)
        
        # Check handlers are registered
        handlers = self.server.protocol_handler.handlers
        self.assertIn("tools/call", handlers)
        self.assertIn("resources/list", handlers)
        self.assertIn("resources/read", handlers)
        self.assertIn("initialize", handlers)
    
    def test_handle_initialize(self):
        result = self.loop.run_until_complete(
            self.server._handle_initialize({})
        )
        
        self.assertEqual(result["protocolVersion"], "2024-11-05")
        self.assertIn("capabilities", result)
        self.assertIn("tools", result["capabilities"])
        self.assertIn("resources", result["capabilities"])
        self.assertIn("serverInfo", result)
        self.assertEqual(result["serverInfo"]["name"], "comfyui-workflow-mcp")
    
    def test_handle_tool_call_open(self):
        params = {
            "name": "open",
            "arguments": {}
        }
        
        result = self.loop.run_until_complete(
            self.server._handle_tool_call(params)
        )
        
        self.assertIsInstance(result, list)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["status"], "ok")
        self.assertIn("workflow_id", result[0]["content"])
    
    def test_handle_tool_call_unknown_tool(self):
        params = {
            "name": "unknown_tool",
            "arguments": {}
        }
        
        with self.assertRaises(ValueError) as context:
            self.loop.run_until_complete(
                self.server._handle_tool_call(params)
            )
        
        self.assertIn("Unknown tool", str(context.exception))
    
    def test_handle_tool_call_with_arguments(self):
        # First create a workflow
        create_params = {
            "name": "open",
            "arguments": {}
        }
        create_result = self.loop.run_until_complete(
            self.server._handle_tool_call(create_params)
        )
        workflow_id = create_result[0]["content"]["workflow_id"]
        
        # Then add a node
        add_params = {
            "name": "add",
            "arguments": {
                "workflow_id": workflow_id,
                "node_class": "TestNode",
                "parameters": {"param": "value"}
            }
        }
        
        # Mock node definitions for this test
        self.server.tools._node_definitions = {
            "TestNode": MagicMock()
        }
        
        result = self.loop.run_until_complete(
            self.server._handle_tool_call(add_params)
        )
        
        self.assertEqual(result[0]["status"], "ok")
        self.assertIn("node_id", result[0]["content"])
    
    def test_handle_resources_list(self):
        result = self.loop.run_until_complete(
            self.server._handle_resources_list({})
        )
        
        self.assertIn("resources", result)
        self.assertEqual(len(result["resources"]), 1)
        
        resource = result["resources"][0]
        self.assertEqual(resource["uri"], "comfyui://node_types")
        self.assertEqual(resource["name"], "node_types")
        self.assertEqual(resource["mimeType"], "text/markdown")
    
    def test_handle_resources_read_node_types(self):
        params = {
            "uri": "comfyui://node_types"
        }
        
        result = self.loop.run_until_complete(
            self.server._handle_resources_read(params)
        )
        
        self.assertIn("contents", result)
        self.assertEqual(len(result["contents"]), 1)
        
        content = result["contents"][0]
        self.assertEqual(content["uri"], "comfyui://node_types")
        self.assertEqual(content["mimeType"], "text/markdown")
        self.assertIn("# ComfyUI Node Types", content["text"])
    
    def test_handle_resources_read_unknown_uri(self):
        params = {
            "uri": "comfyui://unknown"
        }
        
        with self.assertRaises(ValueError) as context:
            self.loop.run_until_complete(
                self.server._handle_resources_read(params)
            )
        
        self.assertIn("Unknown resource URI", str(context.exception))
    
    def test_json_rpc_request_handling(self):
        # Test complete JSON-RPC request flow
        request = {
            "jsonrpc": "2.0",
            "method": "initialize",
            "params": {},
            "id": 1
        }
        
        response_json = self.loop.run_until_complete(
            self.server.protocol_handler.handle_request(json.dumps(request))
        )
        
        response = json.loads(response_json)
        self.assertEqual(response["jsonrpc"], "2.0")
        self.assertEqual(response["id"], 1)
        self.assertIn("result", response)
        self.assertEqual(response["result"]["protocolVersion"], "2024-11-05")
    
    def test_tool_execution_flow(self):
        # Test tool execution through JSON-RPC
        request = {
            "jsonrpc": "2.0",
            "method": "tools/call",
            "params": {
                "name": "open",
                "arguments": {}
            },
            "id": 2
        }
        
        response_json = self.loop.run_until_complete(
            self.server.protocol_handler.handle_request(json.dumps(request))
        )
        
        response = json.loads(response_json)
        self.assertEqual(response["id"], 2)
        self.assertIn("result", response)
        self.assertIsInstance(response["result"], list)
        self.assertEqual(response["result"][0]["status"], "ok")


class TestMCPServerIntegration(unittest.TestCase):
    """Integration tests for the complete MCP server flow"""
    
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        
        # Import NodeDefn, NodeParam, NodeOutput
        from src.defn import NodeDefn, NodeParam, NodeOutput
        
        # Mock node definitions
        self.mock_node_defs = {
            "LoadImage": NodeDefn(
                name="LoadImage",
                class_name="LoadImage",
                input_types=[
                    NodeParam(name="image", type="STRING", required=True, desc={})
                ],
                output_types=[
                    NodeOutput(name="IMAGE", type="IMAGE")
                ],
                category=["image"]
            ),
            "SaveImage": NodeDefn(
                name="SaveImage",
                class_name="SaveImage",
                input_types=[
                    NodeParam(name="images", type="IMAGE", required=True, desc={}),
                    NodeParam(name="filename", type="STRING", required=False, desc={})
                ],
                output_types=[],
                category=["image"]
            )
        }
        
        patcher = patch('src.mcp.tools.collect_defns')
        self.mock_collect_defns = patcher.start()
        self.mock_collect_defns.return_value = self.mock_node_defs
        self.addCleanup(patcher.stop)
        
        self.server = MCPServer()
    
    def tearDown(self):
        self.loop.close()
    
    def _make_request(self, method, params, request_id=1):
        """Helper to make JSON-RPC requests"""
        request = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params,
            "id": request_id
        }
        
        response_json = self.loop.run_until_complete(
            self.server.protocol_handler.handle_request(json.dumps(request))
        )
        
        return json.loads(response_json)
    
    def test_complete_workflow_creation_flow(self):
        # 1. Initialize
        init_response = self._make_request("initialize", {}, 1)
        self.assertEqual(init_response["result"]["protocolVersion"], "2024-11-05")
        
        # 2. Create workflow
        create_response = self._make_request("tools/call", {
            "name": "open",
            "arguments": {}
        }, 2)
        workflow_id = create_response["result"][0]["content"]["workflow_id"]
        
        # 3. Add nodes
        add1_response = self._make_request("tools/call", {
            "name": "add",
            "arguments": {
                "workflow_id": workflow_id,
                "node_class": "LoadImage",
                "parameters": {"image": "test.png"}
            }
        }, 3)
        node1_id = add1_response["result"][0]["content"]["node_id"]
        
        add2_response = self._make_request("tools/call", {
            "name": "add",
            "arguments": {
                "workflow_id": workflow_id,
                "node_class": "SaveImage",
                "parameters": {"filename": "output"}
            }
        }, 4)
        node2_id = add2_response["result"][0]["content"]["node_id"]
        
        # 4. Connect nodes
        connect_response = self._make_request("tools/call", {
            "name": "connect",
            "arguments": {
                "workflow_id": workflow_id,
                "source_node_id": node1_id,
                "source_output_index": 0,
                "target_node_id": node2_id,
                "target_input_index": 0
            }
        }, 5)
        self.assertTrue(connect_response["result"][0]["content"]["success"])
        
        # 5. Validate workflow
        validate_response = self._make_request("tools/call", {
            "name": "validate",
            "arguments": {"workflow_id": workflow_id}
        }, 6)
        self.assertTrue(validate_response["result"][0]["content"]["valid"])
        
        # 6. Dump workflow
        dump_response = self._make_request("tools/call", {
            "name": "dump",
            "arguments": {"workflow_id": workflow_id}
        }, 7)
        workflow_json = json.loads(
            dump_response["result"][0]["content"]["workflow_json"]
        )
        self.assertEqual(len(workflow_json), 2)
        
        # 7. Get resource list
        resources_response = self._make_request("resources/list", {}, 8)
        self.assertEqual(len(resources_response["result"]["resources"]), 1)
        
        # 8. Read node types resource
        read_response = self._make_request("resources/read", {
            "uri": "comfyui://node_types"
        }, 9)
        self.assertIn("# ComfyUI Node Types", 
                     read_response["result"]["contents"][0]["text"])


if __name__ == '__main__':
    unittest.main()