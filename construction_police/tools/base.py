from typing import Protocol

from pydantic import BaseModel

from construction_police.domain import SceneContext, ToolResult


class Tool(Protocol):
    """Contract implemented by deterministic scene-query Tools."""

    name: str
    description: str
    input_schema: type[BaseModel]

    def invoke(self, scene: SceneContext, args: BaseModel) -> ToolResult: ...
