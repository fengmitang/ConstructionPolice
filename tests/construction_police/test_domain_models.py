from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from construction_police.domain import (
    AlignmentMethod,
    AuditLifecycleStatus,
    AuditRun,
    AuditState,
    BoundingBox,
    DrawingStage,
    Evidence,
    ReviewStatus,
    Rule,
    RuleMode,
    RuleResult,
    RuleSet,
    SceneCapabilities,
    SceneContext,
    SceneElement,
    SemanticMapping,
)


def make_rule(rule_id: str = "R001") -> Rule:
    return Rule(
        rule_id=rule_id,
        text="施工大门应设置在指定区域",
        score=0.2,
        entities=["site_gate"],
        mandatory=True,
        mode=RuleMode.SIMPLE,
        verification_spec={"operator": "exists", "entity": "site_gate"},
        source="施工总平面图布置评审原则",
        version="v0.1",
        applicable_stages=[DrawingStage.FOUNDATION],
    )


def make_scene() -> SceneContext:
    return SceneContext(
        scene_id="scene-1",
        drawing_id="drawing-1",
        stage=DrawingStage.FOUNDATION,
        elements=[
            SceneElement(
                element_id="E0001",
                raw_label="大门",
                confidence=0.96,
                bbox=BoundingBox(x_min=10, y_min=20, x_max=40, y_max=60),
            )
        ],
        capabilities=SceneCapabilities(has_bbox=True),
    )


def test_scene_context_round_trip_serialization() -> None:
    scene = make_scene()

    restored = SceneContext.model_validate_json(scene.model_dump_json())

    assert restored == scene
    assert restored.elements[0].bbox.x_max == 40


def test_bbox_rejects_invalid_extents() -> None:
    with pytest.raises(ValidationError, match="maximum coordinates"):
        BoundingBox(x_min=10, y_min=10, x_max=5, y_max=20)


def test_scene_capabilities_must_match_data() -> None:
    with pytest.raises(ValidationError, match="has_bbox"):
        SceneContext(
            scene_id="scene-1",
            drawing_id="drawing-1",
            stage=DrawingStage.FOUNDATION,
            elements=[SceneElement(element_id="E1", raw_label="道路")],
            capabilities=SceneCapabilities(has_bbox=True),
        )


def test_rule_set_rejects_duplicate_rule_ids() -> None:
    with pytest.raises(ValidationError, match="unique"):
        RuleSet(rule_set_id="set-1", name="MVP", version="v0.1", rules=[make_rule(), make_rule()])


def test_drawing_stage_validation_and_serialization() -> None:
    assert {stage.value for stage in DrawingStage} == {
        "FOUNDATION",
        "MAIN_STRUCTURE",
        "DECORATION",
        "TEMP_WATER",
        "TEMP_ELECTRIC",
    }
    scene = make_scene()
    assert scene.stage is DrawingStage.FOUNDATION
    assert SceneContext.model_validate_json(scene.model_dump_json()).stage is DrawingStage.FOUNDATION
    assert Rule.model_validate_json(make_rule().model_dump_json()).applicable_stages == [
        DrawingStage.FOUNDATION
    ]

    with pytest.raises(ValidationError, match="FOUNDATION"):
        SceneContext(
            scene_id="scene-invalid",
            drawing_id="drawing-1",
            stage="UNKNOWN",
        )

    duplicate_stage_rule = make_rule().model_dump()
    duplicate_stage_rule["applicable_stages"] = [
        DrawingStage.FOUNDATION,
        DrawingStage.FOUNDATION,
    ]
    with pytest.raises(ValidationError, match="unique"):
        Rule.model_validate(duplicate_stage_rule)


def test_semantic_mapping_resolution_contract() -> None:
    mapping = SemanticMapping(
        raw_label="出入口",
        canonical_id="site_gate",
        method=AlignmentMethod.ALIAS,
        confidence=0.95,
    )
    assert mapping.canonical_id == "site_gate"

    with pytest.raises(ValidationError, match="cannot have"):
        SemanticMapping(
            raw_label="未知对象",
            canonical_id="invented",
            method=AlignmentMethod.UNRESOLVED,
        )


def test_only_fail_result_can_deduct_score() -> None:
    with pytest.raises(ValidationError, match="only FAIL"):
        RuleResult(
            rule_id="R001",
            status=ReviewStatus.NEED_REVIEW,
            deduction=0.2,
            reason="缺少比例尺",
        )

    failed = RuleResult(
        rule_id="R001",
        status=ReviewStatus.FAIL,
        deduction=0.2,
        evidence=[Evidence(tool="find_elements", value=False)],
        reason="未找到大门",
    )
    assert failed.deduction == 0.2


def test_audit_state_and_run_contracts() -> None:
    state = AuditState(scene=make_scene(), rules=[make_rule()])
    assert state.score == 0

    started_at = datetime.now(UTC)
    with pytest.raises(ValidationError, match="earlier"):
        AuditRun(
            run_id="run-1",
            task_id="task-1",
            status=AuditLifecycleStatus.COMPLETED,
            started_at=started_at,
            completed_at=started_at - timedelta(seconds=1),
        )
