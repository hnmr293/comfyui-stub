from aiohttp import web
from server import PromptServer
import asyncio
import json

from .src.defn import collect_defns
from .src.make_json import create_schema_for_api
from .src.gen_stub import generate_stub
from .src.mcp.server import MCPServer


@PromptServer.instance.routes.get("/node-api-schema")
async def get_node_schema(request):
    defns = list(collect_defns().values())
    schema = create_schema_for_api(defns)
    return web.json_response(schema)


@PromptServer.instance.routes.get("/node-api-stub")
async def get_node_stubs(request):
    defns = list(collect_defns().values())
    stub = generate_stub(defns)
    return web.Response(
        text=stub,
        content_type="text/plain",
        charset="utf-8",
    )


# MCP Server instance (shared across requests)
_mcp_server = None


def get_mcp_server():
    global _mcp_server
    if _mcp_server is None:
        _mcp_server = MCPServer()
    return _mcp_server


@PromptServer.instance.routes.post("/node-api-workflow/mcp")
async def handle_mcp_request(request):
    """Handle MCP requests over HTTP"""
    try:
        # Get request body
        body = await request.text()

        # Get MCP server instance
        mcp_server = get_mcp_server()

        # Process request through protocol handler
        response = await mcp_server.protocol_handler.handle_request(body)

        # Return response
        return web.Response(text=response, content_type="application/json", charset="utf-8")
    except Exception as e:
        # Return JSON-RPC error
        error_response = {
            "jsonrpc": "2.0",
            "error": {"code": -32603, "message": "Internal error", "data": {"details": str(e)}},
        }
        return web.Response(
            text=json.dumps(error_response),
            content_type="application/json",
            charset="utf-8",
            status=200,  # JSON-RPC errors still use 200 OK
        )
