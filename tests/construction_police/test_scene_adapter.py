import asyncio
from pathlib import Path

import pytest
from pydantic import ValidationError

from construction_police.domain import DrawingStage
from construction_police.scene import (
    CVConnectionError,
    CVResponse,
    SceneAdapter,
    SceneAdapterError,
)

FIXTURE_PATH = Path("tests/fixtures/cv/yyh_yolo_detection_response.json")


def fixture_response() -> CVResponse:
    return CVResponse.model_validate_json(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_adapts_normal_detection_response() -> None:
    scene = SceneAdapter().adapt(
        fixture_response(),
        scene_id="scene-1",
        drawing_id="drawing-1",
        stage=DrawingStage.FOUNDATION,
        image_width=1600,
        image_height=900,
    )

    assert [element.element_id for element in scene.elements] == ["E0001", "E0002"]
    assert scene.elements[0].raw_label == "大门"
    assert scene.elements[0].canonical_class is None
    assert scene.elements[0].category == "临时设施"
    assert scene.elements[0].bbox.x_min == 128
    assert scene.elements[0].attributes["color"] == [255, 128, 0]
    assert scene.capabilities.has_bbox is True
    assert scene.capabilities.has_scale is False


def test_adapts_empty_detections() -> None:
    response = CVResponse.model_validate(
        {"success": True, "data": {"detections": [], "class_counts": {}}}
    )

    scene = SceneAdapter().adapt(
        response,
        scene_id="scene-empty",
        drawing_id="drawing-1",
        stage=DrawingStage.MAIN_STRUCTURE,
    )

    assert scene.elements == []
    assert scene.capabilities.has_bbox is False


def test_allows_missing_optional_detection_fields() -> None:
    response = CVResponse.model_validate(
        {"success": True, "data": {"detections": [{"class": "  大门  "}]}}
    )

    scene = SceneAdapter().adapt(
        response,
        scene_id="scene-partial",
        drawing_id="drawing-1",
        stage=DrawingStage.DECORATION,
    )

    element = scene.elements[0]
    assert element.raw_label == "大门"
    assert element.bbox is None
    assert element.confidence is None
    assert element.category is None
    assert scene.capabilities.has_bbox is False


@pytest.mark.parametrize(
    "bbox",
    [
        [1, 2, 3],
        [10, 10, 5, 20],
        {"left": 1, "top": 2, "right": 3, "bottom": 4},
        ["not-a-number", 2, 3, 4],
    ],
)
def test_rejects_invalid_bbox(bbox) -> None:
    response = CVResponse.model_validate(
        {"success": True, "data": {"detections": [{"class": "道路", "bbox": bbox}]}}
    )

    with pytest.raises(SceneAdapterError, match="invalid bbox"):
        SceneAdapter().adapt(
            response,
            scene_id="scene-invalid",
            drawing_id="drawing-1",
            stage=DrawingStage.FOUNDATION,
        )


def test_rejects_missing_class_and_invalid_response() -> None:
    response = CVResponse.model_validate(
        {"success": True, "data": {"detections": [{"bbox": [1, 2, 3, 4]}]}}
    )
    with pytest.raises(SceneAdapterError, match="missing class"):
        SceneAdapter().adapt(
            response,
            scene_id="scene-invalid",
            drawing_id="drawing-1",
            stage=DrawingStage.FOUNDATION,
        )

    with pytest.raises(ValidationError, match="require data"):
        CVResponse.model_validate({"success": True})


def test_propagates_cv_call_failure() -> None:
    class OfflineCVClient:
        async def detect_image(self, **_):
            raise CVConnectionError("connection refused")

    adapter = SceneAdapter(cv_client=OfflineCVClient())
    with pytest.raises(CVConnectionError, match="connection refused"):
        asyncio.run(
            adapter.from_image(
                scene_id="scene-1",
                drawing_id="drawing-1",
                stage=DrawingStage.FOUNDATION,
                filename="drawing.png",
                content=b"image-bytes",
                content_type="image/png",
            )
        )
