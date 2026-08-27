from typing import Annotated

from pydantic import Field, JsonValue, model_validator

from construction_police.domain.common import DomainModel, Identifier, NonEmptyText
from construction_police.domain.stages import DrawingStage

Coordinate = Annotated[float, Field(allow_inf_nan=False)]


class Drawing(DomainModel):
    drawing_id: Identifier
    filename: NonEmptyText
    content_type: NonEmptyText
    size_bytes: int = Field(ge=0)
    checksum_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


class Point(DomainModel):
    x: Coordinate
    y: Coordinate


class BoundingBox(DomainModel):
    x_min: Coordinate
    y_min: Coordinate
    x_max: Coordinate
    y_max: Coordinate

    @model_validator(mode="after")
    def validate_extents(self) -> "BoundingBox":
        if self.x_max <= self.x_min or self.y_max <= self.y_min:
            raise ValueError("bbox maximum coordinates must be greater than minimum coordinates")
        return self


class SceneCapabilities(DomainModel):
    has_bbox: bool = False
    has_polygon: bool = False
    has_scale: bool = False
    has_topology: bool = False


class SceneElement(DomainModel):
    element_id: Identifier
    raw_label: NonEmptyText
    canonical_class: Identifier | None = None
    category: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)
    bbox: BoundingBox | None = None
    polygon: list[Point] | None = Field(default=None, min_length=3)
    attributes: dict[str, JsonValue] = Field(default_factory=dict)


class SceneContext(DomainModel):
    scene_id: Identifier
    drawing_id: Identifier
    stage: DrawingStage
    image_width: int | None = Field(default=None, gt=0)
    image_height: int | None = Field(default=None, gt=0)
    scale: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    elements: list[SceneElement] = Field(default_factory=list)
    capabilities: SceneCapabilities = Field(default_factory=SceneCapabilities)

    @model_validator(mode="after")
    def validate_capabilities(self) -> "SceneContext":
        if self.capabilities.has_scale != (self.scale is not None):
            raise ValueError("has_scale must reflect whether scale is available")
        if self.capabilities.has_bbox and any(item.bbox is None for item in self.elements):
            raise ValueError("has_bbox requires every scene element to have a bbox")
        if self.capabilities.has_polygon and any(item.polygon is None for item in self.elements):
            raise ValueError("has_polygon requires every scene element to have a polygon")
        return self
