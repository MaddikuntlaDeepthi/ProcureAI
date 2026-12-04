
import re

from app.tools.base_tool import BaseTool


class ToolRegistry:

    def __init__(self):

        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:

        if not isinstance(tool, BaseTool):
            raise TypeError(
                "Only BaseTool instances can be registered"
            )

        if not re.fullmatch(
            r"[a-zA-Z0-9_-]{1,64}",
            tool.name
        ):
            raise ValueError("Invalid tool name")

        if tool.name in self._tools:
            raise ValueError(
                f"Tool already registered: {tool.name}"
            )

        if tool.read_only is not True:
            raise ValueError(
                "Only read-only tools are supported"
            )

        self._tools[tool.name] = tool

    def get_tool(self, name: str) -> BaseTool:

        if name not in self._tools:
            raise LookupError(
                f"Tool not registered: {name}"
            )

        return self._tools[name]

    def has_tool(self, name: str) -> bool:

        return name in self._tools

    def list_tools(self) -> list[str]:

        return sorted(self._tools.keys())

    def count(self) -> int:

        return len(self._tools)

    def get_definitions(
        self,
        allowed_tools: set[str] | None = None
    ) -> list[dict]:

        return [
            self._tools[name].get_definition()
            for name in self.list_tools()
            if allowed_tools is None
            or name in allowed_tools
        ]

    def get_metadata(self) -> list[dict]:

        return [
            self._tools[name].get_metadata()
            for name in self.list_tools()
        ]

    @staticmethod
    def error_response(
        name: str,
        code: str,
        message: str
    ) -> dict:

        return {
            "tool_name": name,
            "tool_version": None,
            "status": "REGISTRY_ERROR",
            "data": None,
            "error": {
                "code": code,
                "message": message
            },
            "execution_time_seconds": 0.0
        }

    def execute(
        self,
        name: str,
        arguments: str | dict,
        allowed_tools: set[str] | None = None
    ) -> dict:

        if not isinstance(name, str):

            return self.error_response(
                "INVALID_TOOL_NAME",
                "INVALID_TOOL_NAME",
                "Tool name must be a string"
            )

        if (
            allowed_tools is not None
            and name not in allowed_tools
        ):

            return self.error_response(
                name,
                "TOOL_NOT_ALLOWED",
                "Tool execution is not permitted"
            )

        if not self.has_tool(name):

            return self.error_response(
                name,
                "TOOL_NOT_FOUND",
                "Requested tool is not registered"
            )

        tool = self.get_tool(name)

        return tool.execute(arguments)
