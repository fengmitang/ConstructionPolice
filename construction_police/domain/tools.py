from pydantic import Field, JsonValue, model_validator

from construction_police.domain.common import DomainModel, Identifier


class ToolResult(DomainModel):
    """Structured observation returned by a deterministic Tool invocation."""

    tool: Identifier
    success: bool
    value: JsonValue = None
    element_ids: list[Identifier] = Field(default_factory=list)
    raw_values: dict[str, JsonValue] = Field(default_factory=dict)
    missing_capabilities: list[Identifier] = Field(default_factory=list)
    error: str | None = None

    @model_validator(mode="after")
    def validate_outcome(self) -> "ToolResult":
        if self.success and (self.error is not None or self.missing_capabilities):
            raise ValueError(
                "successful ToolResult cannot contain an error or missing capabilities"
            )
        if not self.success and self.error is None and not self.missing_capabilities:
            raise ValueError(
                "failed ToolResult requires an error or missing capabilities"
            )
        return self
