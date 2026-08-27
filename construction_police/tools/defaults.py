from construction_police.tools.registry import ToolRegistry
from construction_police.tools.scene import (
    CountElementsTool,
    ElementExistsTool,
    FindElementsTool,
)


def build_default_tool_registry() -> ToolRegistry:
    return ToolRegistry(
        [
            FindElementsTool(),
            CountElementsTool(),
            ElementExistsTool(),
        ]
    )
