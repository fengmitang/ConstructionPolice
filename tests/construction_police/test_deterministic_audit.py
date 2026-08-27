from construction_police.audit import count_elements, element_exists, find_elements
from construction_police.domain import DrawingStage, SceneContext, SceneElement


def make_scene(*canonical_classes: str | None) -> SceneContext:
    return SceneContext(
        scene_id="scene-audit",
        drawing_id="drawing-audit",
        stage=DrawingStage.FOUNDATION,
        elements=[
            SceneElement(
                element_id=f"element-{index}",
                raw_label=canonical_class or "未对齐对象",
                canonical_class=canonical_class,
            )
            for index, canonical_class in enumerate(canonical_classes, start=1)
        ],
    )


def test_find_elements_matches_only_the_requested_canonical_class() -> None:
    scene = make_scene("site_gate", "road", "site_gate", None)

    matches = find_elements(scene, "site_gate")

    assert [element.element_id for element in matches] == ["element-1", "element-3"]


def test_count_elements_counts_matching_classes_and_reports_zero() -> None:
    scene = make_scene("site_gate", "site_gate", "road")

    assert count_elements(scene, "site_gate") == 2
    assert count_elements(scene, "tower_crane") == 0


def test_element_exists_handles_present_and_missing_classes() -> None:
    scene = make_scene("site_gate", "road")

    assert element_exists(scene, "site_gate") is True
    assert element_exists(scene, "tower_crane") is False
