from collections.abc import Iterable, Mapping

from pydantic import JsonValue, ValidationError

from construction_police.domain import SceneContext, ToolResult
from construction_police.tools.base import Tool
from construction_police.tools.exceptions import (
    DuplicateToolError,
    InvalidToolArgumentsError,
    UnknownToolError,
)


class ToolRegistry:
    """Register deterministic Tools and invoke them through validated arguments."""

    def __init__(self, tools: Iterable[Tool] = ()) -> None:
        self._tools: dict[str, Tool] = {}
        for tool in tools:
            self.register(tool)

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise DuplicateToolError(f"Tool already registered: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool:
        try:
            return self._tools[name]
        except KeyError as exc:
            raise UnknownToolError(f"Unknown Tool: {name}") from exc

    def list_specs(self) -> list[dict[str, JsonValue]]:
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "input_schema": tool.input_schema.model_json_schema(),
            }
            for tool in self._tools.values()
        ]

    def invoke(
        self,
        name: str,
        scene: SceneContext,
        args: Mapping[str, object],
    ) -> ToolResult:
        tool = self.get(name)
        try:
            validated_args = tool.input_schema.model_validate(args)
        except ValidationError as exc:
            raise InvalidToolArgumentsError(
                f"Invalid arguments for Tool {name}: {exc}"
            ) from exc

        try:
            result = tool.invoke(scene, validated_args)
        except Exception as exc:
            return ToolResult(
                tool=name,
                success=False,
                error=f"Tool execution failed: {exc}",
            )

        if not isinstance(result, ToolResult):
            return ToolResult(
                tool=name,
                success=False,
                error=f"Tool returned invalid result type: {type(result).__name__}",
            )
        if result.tool != name:
            return ToolResult(
                tool=name,
                success=False,
                error=f"Tool returned result for unexpected name: {result.tool}",
            )
        return result
