import json
from typing import Dict, Any
import asyncio
import requests

from .protocol import MCPProtocolHandler, StdioTransport
from .workflow import WorkflowManager
from .tools import MCPTools


class MCPServer:
    def __init__(self):
        self.workflow_manager = WorkflowManager()
        self.tools = MCPTools(self.workflow_manager)
        self.protocol_handler = MCPProtocolHandler()
        self._setup_handlers()

    def _setup_handlers(self):
        """Register all tool handlers"""
        # Tools
        self.protocol_handler.register_handler("tools/call", self._handle_tool_call)
        self.protocol_handler.register_handler("tools/list", self._handle_tools_list)

        # Resources
        self.protocol_handler.register_handler("resources/list", self._handle_resources_list)
        self.protocol_handler.register_handler("resources/read", self._handle_resources_read)

        # Initialize
        self.protocol_handler.register_handler("initialize", self._handle_initialize)

    async def _handle_initialize(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Handle MCP initialize request"""
        return {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {"listChanged": False}, "resources": {"subscribe": False, "listChanged": False}},
            "serverInfo": {"name": "comfyui-workflow-mcp", "version": "1.0.0"},
        }

    async def _handle_tool_call(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Handle tool execution requests"""
        tool_name = params.get("name")
        tool_args = params.get("arguments", {})

        # Map tool names to methods
        tool_map = {
            "open": lambda: self.tools.open(),
            "dump": lambda: self.tools.dump(tool_args.get("workflow_id")),
            "add": lambda: self.tools.add(
                tool_args.get("workflow_id"), tool_args.get("node_class"), tool_args.get("parameters", {})
            ),
            "remove": lambda: self.tools.remove(tool_args.get("workflow_id"), tool_args.get("node_id")),
            "node_info": lambda: self.tools.node_info(tool_args.get("workflow_id"), tool_args.get("node_id")),
            "connect": lambda: self.tools.connect(
                tool_args.get("workflow_id"),
                tool_args.get("source_node_id"),
                tool_args.get("source_output_index"),
                tool_args.get("target_node_id"),
                tool_args.get("target_input_index"),
            ),
            "validate": lambda: self.tools.validate(tool_args.get("workflow_id")),
            "search_node": lambda: self.tools.search_node(tool_args.get("query"), tool_args.get("limit", 100)),
        }

        if tool_name not in tool_map:
            raise ValueError(f"Unknown tool: {tool_name}")

        result = await tool_map[tool_name]()
        return {
            "content": [
                {
                    "type": "text",
                    "text": json.dumps(result, indent=2),
                }
            ]
        }

    async def _handle_tools_list(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """List available tools"""
        return {
            "tools": [
                {
                    "name": "open",
                    "description": "Create a new empty workflow",
                    "inputSchema": {"type": "object", "properties": {}, "required": []},
                },
                {
                    "name": "dump",
                    "description": "Export workflow as ComfyUI API JSON",
                    "inputSchema": {
                        "type": "object",
                        "properties": {"workflow_id": {"type": "string", "description": "Workflow UUID"}},
                        "required": ["workflow_id"],
                    },
                },
                {
                    "name": "add",
                    "description": "Add a node to the workflow (can be called in parallel)",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "workflow_id": {"type": "string", "description": "Workflow UUID"},
                            "node_class": {"type": "string", "description": "Node class name"},
                            "parameters": {"type": "object", "description": "Node parameters"},
                        },
                        "required": ["workflow_id", "node_class"],
                    },
                },
                {
                    "name": "remove",
                    "description": "Remove a node from the workflow (can be called in parallel)",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "workflow_id": {"type": "string", "description": "Workflow UUID"},
                            "node_id": {"type": "string", "description": "Node UUID"},
                        },
                        "required": ["workflow_id", "node_id"],
                    },
                },
                {
                    "name": "node_info",
                    "description": "Get detailed information about a node (can be called in parallel)",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "workflow_id": {"type": "string", "description": "Workflow UUID"},
                            "node_id": {"type": "string", "description": "Node UUID"},
                        },
                        "required": ["workflow_id", "node_id"],
                    },
                },
                {
                    "name": "connect",
                    "description": "Connect two nodes (can be called in parallel)",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "workflow_id": {"type": "string", "description": "Workflow UUID"},
                            "source_node_id": {"type": "string", "description": "Source node UUID"},
                            "source_output_index": {"type": "integer", "description": "Source output index"},
                            "target_node_id": {"type": "string", "description": "Target node UUID"},
                            "target_input_index": {"type": "integer", "description": "Target input index"},
                        },
                        "required": [
                            "workflow_id",
                            "source_node_id",
                            "source_output_index",
                            "target_node_id",
                            "target_input_index",
                        ],
                    },
                },
                {
                    "name": "validate",
                    "description": "Validate workflow for errors",
                    "inputSchema": {
                        "type": "object",
                        "properties": {"workflow_id": {"type": "string", "description": "Workflow UUID"}},
                        "required": ["workflow_id"],
                    },
                },
                {
                    "name": "search_node",
                    "description": "Search for nodes by name (partial matching) eg. 'image' -> ['EmptyLatentImage', ...]",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "query": {"type": "string", "description": "Search query"},
                            "limit": {"type": "integer", "description": "Maximum number of results (default: 100)"},
                        },
                        "required": ["query"],
                    },
                },
            ]
        }

    async def _handle_resources_list(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """List available resources"""
        return {
            "resources": [
                {
                    "uri": "comfyui://node_types",
                    "name": "node_types",
                    "description": "Available ComfyUI node types and their documentation",
                    "mimeType": "text/markdown",
                },
                {
                    "uri": "comfyui://models",
                    "name": "models",
                    "description": "Available model (checkpoint) names",
                    "mimeType": "application/json",
                },
                {
                    "uri": "comfyui://vae",
                    "name": "vae",
                    "description": "Available VAE model (checkpoint) names",
                    "mimeType": "text/markdown",
                },
            ]
        }

    async def _handle_resources_read(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Read a specific resource"""
        uri = params.get("uri")

        if uri == "comfyui://node_types":
            content = self.tools.get_node_types_resource()
            return {"contents": [{"uri": uri, "mimeType": "text/markdown", "text": content}]}

        if uri == "comfyui://models":
            content = requests.get("http://localhost:8188/models/checkpoints").json()
            return {"contents": [{"uri": uri, "mimeType": "application/json", "text": json.dumps(content)}]}

        if uri == "comfyui://vae":
            content = requests.get("http://localhost:8188/models/vae").text
            return {"contents": [{"uri": uri, "mimeType": "text/markdown", "text": content}]}

        raise ValueError(f"Unknown resource URI: {uri}")

    async def start(self):
        """Start the MCP server"""
        transport = StdioTransport(self.protocol_handler)
        await transport.start()


async def main():
    """Main entry point for standalone MCP server"""
    server = MCPServer()
    await server.start()


if __name__ == "__main__":
    asyncio.run(main())
