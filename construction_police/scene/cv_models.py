from typing import Any

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator


class CVDetection(BaseModel):
    """Upstream detection as received; SceneAdapter owns canonical validation."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    bbox: JsonValue = None
    confidence: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)
    class_name: str | None = Field(default=None, alias="class")
    category: str | None = None
    color: JsonValue = None


class CVDetectionData(BaseModel):
    model_config = ConfigDict(extra="allow")

    detections: list[CVDetection] = Field(default_factory=list)
    class_counts: dict[str, "CVClassCountGroup"] = Field(default_factory=dict)
    detected_image: str | None = None
    message: str | None = None


class CVClassCountGroup(BaseModel):
    model_config = ConfigDict(extra="forbid")

    count: int = Field(ge=0)
    items: list[str] = Field(default_factory=list)


class CVResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    success: bool
    data: CVDetectionData | None = None
    message: str | None = None

    @model_validator(mode="after")
    def validate_success_data(self) -> "CVResponse":
        if self.success and self.data is None:
            raise ValueError("successful CV responses require data")
        return self

    @classmethod
    def from_payload(cls, payload: Any) -> "CVResponse":
        return cls.model_validate(payload)
