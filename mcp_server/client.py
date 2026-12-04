
import os
import sys
import json
import asyncio

from contextlib import AsyncExitStack
from datetime import timedelta

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class MCPClientError(RuntimeError):

    pass


class ProcureAIMCPClient:

    VERSION = "1.0.0"

    ALLOWED_TOOLS = frozenset({
        "search_suppliers",
        "search_products",
        "calculate_procurement_cost",
        "evaluate_quotations",
        "match_invoice"
    })

    def __init__(self):

        self.session = None
        self.exit_stack = None
        self.connected = False
        self.discovered_tools = {}

    async def connect(self):

        if self.connected:
            return

        self.exit_stack = AsyncExitStack()

        try:

            server_parameters = StdioServerParameters(
                command=sys.executable,
                args=["-m", "mcp_server.server"],
                env=dict(os.environ)
            )

            read_stream, write_stream = (
                await self.exit_stack.enter_async_context(
                    stdio_client(server_parameters)
                )
            )

            self.session = (
                await self.exit_stack.enter_async_context(
                    ClientSession(
                        read_stream,
                        write_stream,
                        read_timeout_seconds=timedelta(
                            seconds=30
                        )
                    )
                )
            )

            await self.session.initialize()

            self.connected = True

            await self.list_tools()

        except Exception as exc:

            await self.close()

            raise MCPClientError(
                "Unable to initialize MCP connection."
            ) from exc

    def ensure_connected(self):

        if not self.connected or self.session is None:

            raise MCPClientError(
                "MCP client is not connected."
            )

    async def list_tools(self):

        self.ensure_connected()

        response = await self.session.list_tools()

        tools = []

        for tool in response.tools:

            if tool.name not in self.ALLOWED_TOOLS:
                continue

            tools.append({
                "name": tool.name,
                "description": tool.description,
                "input_schema": tool.inputSchema
            })

        self.discovered_tools = {
            tool["name"]: tool
            for tool in tools
        }

        return tools

    async def call_tool(
        self,
        tool_name: str,
        arguments: dict
    ):

        self.ensure_connected()

        if tool_name not in self.ALLOWED_TOOLS:

            raise MCPClientError(
                "Requested tool is not permitted."
            )

        if tool_name not in self.discovered_tools:

            raise MCPClientError(
                "Requested tool is not available."
            )

        if not isinstance(arguments, dict):

            raise MCPClientError(
                "Tool arguments must be a dictionary."
            )

        try:

            response = await self.session.call_tool(
                name=tool_name,
                arguments=arguments
            )

            if response.isError:

                return {
                    "tool_name": tool_name,
                    "status": "MCP_TOOL_ERROR",
                    "data": None,
                    "error": {
                        "code": "TOOL_CALL_FAILED",
                        "message": (
                            "MCP tool execution failed."
                        )
                    }
                }

            structured_content = getattr(
                response,
                "structuredContent",
                None
            )

            if isinstance(structured_content, dict):

                if (
                    "status" not in structured_content
                    and isinstance(
                        structured_content.get("result"),
                        dict
                    )
                ):

                    structured_content = (
                        structured_content["result"]
                    )

                return structured_content

            for item in response.content:

                if getattr(item, "type", None) == "text":

                    try:

                        payload = json.loads(item.text)

                        if isinstance(payload, dict):

                            return payload

                    except json.JSONDecodeError:

                        continue

            raise MCPClientError(
                "Invalid MCP response format."
            )

        except MCPClientError:

            raise

        except Exception as exc:

            raise MCPClientError(
                "MCP tool communication failed."
            ) from exc

    async def close(self):

        try:

            if self.exit_stack is not None:

                await self.exit_stack.aclose()

        finally:

            self.session = None
            self.exit_stack = None
            self.connected = False
            self.discovered_tools = {}

    async def __aenter__(self):

        await self.connect()

        return self

    async def __aexit__(
        self,
        exc_type,
        exc_value,
        traceback
    ):

        await self.close()


async def main():

    print("=" * 60)
    print("PROCUREAI MCP CLIENT")
    print("=" * 60)

    async with ProcureAIMCPClient() as client:

        print("MCP connection established")

        tools = await client.list_tools()

        print("\nDiscovered tools:", len(tools))

        for tool in tools:

            print("-", tool["name"])

        result = await client.call_tool(
            "calculate_procurement_cost",
            {
                "unit_price": "45000.00",
                "quantity": 10
            }
        )

        print("\nCost calculation response:")

        print(
            json.dumps(
                result,
                indent=2,
                ensure_ascii=False
            )
        )

        if result.get("status") != "SUCCESS":

            raise MCPClientError(
                "Cost calculation verification failed."
            )

    print("\nMCP connection closed successfully")


if __name__ == "__main__":

    asyncio.run(main())
