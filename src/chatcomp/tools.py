"""Optional MCP client. No tool is exposed to a script without an explicit allowlist."""

import json
import shlex
import sys
from contextlib import AsyncExitStack, asynccontextmanager

from .logging_setup import logger


@asynccontextmanager
async def connect(args):
    if not (args.mcp_http or args.mcp_stdio):
        yield None
        return
    try:
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        from mcp.client.streamable_http import streamable_http_client
    except ImportError as error:
        raise ValueError("Install chatcomp[mcp] for MCP support") from error

    async with AsyncExitStack() as stack:
        if args.mcp_stdio:
            argv = shlex.split(args.mcp_stdio)
            if not argv:
                raise ValueError("Missing MCP command")
            # The SDK default binds stderr at import, which can outlive a previous CLI invocation.
            transport = stdio_client(StdioServerParameters(command=argv[0], args=argv[1:]), errlog=sys.stderr)
        else:
            transport = streamable_http_client(args.mcp_http)
        read, write, *_ = await stack.enter_async_context(transport)
        client = await stack.enter_async_context(ClientSession(read, write))
        await client.initialize()
        tools = {}
        cursor = None
        while True:
            page = await client.list_tools(cursor=cursor)
            for tool in page.tools:
                if args.chat or tool.name in args.allow_tool:
                    tools[tool.name] = {
                        "type": "function",
                        "function": {
                            "name": tool.name,
                            "description": tool.description or "",
                            "parameters": tool.inputSchema,
                        },
                    }
            cursor = page.nextCursor
            if not cursor:
                break
        missing = set(args.allow_tool) - tools.keys()
        if missing:
            raise ValueError("Unavailable MCP tools: " + ", ".join(sorted(missing)))
        yield ToolSet(client, tools, set(args.allow_tool))


class ToolSet:
    def __init__(self, client, tools, allowed):
        self.client = client
        self.tools = tools
        self.allowed = allowed

    async def call(self, call, confirm):
        function = call["function"]
        name = function["name"]
        if name not in self.tools:
            return "Tool unavailable"
        try:
            arguments = json.loads(function["arguments"])
            if not isinstance(arguments, dict):
                return "Tool arguments must be a JSON object"
            if name not in self.allowed and not confirm(name, arguments):
                return "Tool call declined"
            result = await self.client.call_tool(name, arguments)
            return result.model_dump_json(exclude_none=True, by_alias=True)
        except Exception as error:  # noqa: BLE001 - return the failure to the model
            logger.warning("Tool failed (%s)", type(error).__name__, exc_info=True)
            return "Tool failed: " + type(error).__name__
