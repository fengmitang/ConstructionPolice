from typing import Protocol

from pydantic import JsonValue, ValidationError

from construction_police.domain.scene import (
    BoundingBox,
    SceneCapabilities,
    SceneContext,
    SceneElement,
)
from construction_police.domain.stages import DrawingStage
from construction_police.scene.cv_models import CVDetection, CVResponse


class CVDetector(Protocol):
    async def detect_image(
        self,
        *,
        filename: str,
        content: bytes,
        content_type: str = "application/octet-stream",
    ) -> CVResponse: ...


class SceneAdapterError(ValueError):
    pass


class SceneAdapter:
    def __init__(self, cv_client: CVDetector | None = None) -> None:
        self.cv_client = cv_client

    def adapt(
        self,
        response: CVResponse,
        *,
        scene_id: str,
        drawing_id: str,
        stage: DrawingStage,
        image_width: int | None = None,
        image_height: int | None = None,
        scale: float | None = None,
    ) -> SceneContext:
        if not response.success or response.data is None:
            raise SceneAdapterError("cannot adapt an unsuccessful CV response")

        data_extra = response.data.model_extra or {}
        resolved_width = (
            image_width
            if image_width is not None
            else self._optional_int(data_extra.get("image_width"))
        )
        resolved_height = (
            image_height
            if image_height is not None
            else self._optional_int(data_extra.get("image_height"))
        )
        elements = [
            self._adapt_detection(detection, index)
            for index, detection in enumerate(response.data.detections, start=1)
        ]
        capabilities = SceneCapabilities(
            has_bbox=bool(elements) and all(element.bbox is not None for element in elements),
            has_polygon=False,
            has_scale=scale is not None,
            has_topology=False,
        )
        try:
            return SceneContext(
                scene_id=scene_id,
                drawing_id=drawing_id,
                stage=stage,
                image_width=resolved_width,
                image_height=resolved_height,
                scale=scale,
                elements=elements,
                capabilities=capabilities,
            )
        except ValidationError as exc:
            raise SceneAdapterError(f"invalid scene metadata: {exc}") from exc

    async def from_image(
        self,
        *,
        scene_id: str,
        drawing_id: str,
        stage: DrawingStage,
        filename: str,
        content: bytes,
        content_type: str = "application/octet-stream",
        image_width: int | None = None,
        image_height: int | None = None,
        scale: float | None = None,
    ) -> SceneContext:
        if self.cv_client is None:
            raise RuntimeError("SceneAdapter.from_image requires a CV client")
        response = await self.cv_client.detect_image(
            filename=filename,
            content=content,
            content_type=content_type,
        )
        return self.adapt(
            response,
            scene_id=scene_id,
            drawing_id=drawing_id,
            stage=stage,
            image_width=image_width,
            image_height=image_height,
            scale=scale,
        )

    def _adapt_detection(self, detection: CVDetection, index: int) -> SceneElement:
        raw_label = (detection.class_name or "").strip()
        if not raw_label:
            raise SceneAdapterError(f"detection {index} is missing class")

        attributes: dict[str, JsonValue] = {"source_index": index - 1}
        if detection.color is not None:
            attributes["color"] = detection.color
        attributes.update(detection.model_extra or {})

        return SceneElement(
            element_id=f"E{index:04d}",
            raw_label=raw_label,
            canonical_class=None,
            category=self._optional_text(detection.category),
            confidence=detection.confidence,
            bbox=self._adapt_bbox(detection.bbox, index),
            attributes=attributes,
        )

    def _adapt_bbox(self, raw_bbox: JsonValue, index: int) -> BoundingBox | None:
        if raw_bbox is None:
            return None
        try:
            if isinstance(raw_bbox, list) and len(raw_bbox) == 4:
                x_min, y_min, x_max, y_max = raw_bbox
            elif isinstance(raw_bbox, dict):
                if {"x_min", "y_min", "x_max", "y_max"} <= raw_bbox.keys():
                    x_min = raw_bbox["x_min"]
                    y_min = raw_bbox["y_min"]
                    x_max = raw_bbox["x_max"]
                    y_max = raw_bbox["y_max"]
                elif {"x1", "y1", "x2", "y2"} <= raw_bbox.keys():
                    x_min = raw_bbox["x1"]
                    y_min = raw_bbox["y1"]
                    x_max = raw_bbox["x2"]
                    y_max = raw_bbox["y2"]
                elif {"x", "y", "width", "height"} <= raw_bbox.keys():
                    x_min = raw_bbox["x"]
                    y_min = raw_bbox["y"]
                    x_max = float(raw_bbox["x"]) + float(raw_bbox["width"])
                    y_max = float(raw_bbox["y"]) + float(raw_bbox["height"])
                else:
                    raise ValueError("unsupported bbox object keys")
            else:
                raise ValueError("bbox must be a four-item list or supported object")
            return BoundingBox(
                x_min=float(x_min),
                y_min=float(y_min),
                x_max=float(x_max),
                y_max=float(y_max),
            )
        except (TypeError, ValueError, ValidationError) as exc:
            raise SceneAdapterError(f"detection {index} has invalid bbox: {raw_bbox!r}") from exc

    @staticmethod
    def _optional_text(value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @staticmethod
    def _optional_int(value: JsonValue) -> int | None:
        if value is None:
            return None
        if isinstance(value, bool):
            raise SceneAdapterError(f"invalid image dimension: {value!r}")
        try:
            converted = int(value)
        except (TypeError, ValueError) as exc:
            raise SceneAdapterError(f"invalid image dimension: {value!r}") from exc
        if isinstance(value, float) and value != converted:
            raise SceneAdapterError(f"invalid image dimension: {value!r}")
        return converted
