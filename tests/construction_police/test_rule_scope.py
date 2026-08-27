from construction_police.domain import DrawingStage, SceneContext, SceneElement
from construction_police.rules import RuleScopeSelector, load_rule_set


def make_scene(stage: DrawingStage, *canonical_classes: str) -> SceneContext:
    return SceneContext(
        scene_id=f"scene-{stage.value.lower()}",
        drawing_id="drawing-1",
        stage=stage,
        elements=[
            SceneElement(
                element_id=f"E{index}",
                raw_label=canonical_class,
                canonical_class=canonical_class,
            )
            for index, canonical_class in enumerate(canonical_classes, start=1)
        ],
    )


def test_foundation_scope_contains_every_applicable_rule() -> None:
    rule_set = load_rule_set()
    selected = RuleScopeSelector(rule_set).select(make_scene(DrawingStage.FOUNDATION))

    expected = [
        rule for rule in rule_set.rules if DrawingStage.FOUNDATION in rule.applicable_stages
    ]
    assert selected == expected
    assert len(selected) == 12


def test_missing_tower_crane_does_not_remove_tower_crane_existence_rule() -> None:
    selector = RuleScopeSelector(load_rule_set())
    selected = selector.select(
        make_scene(DrawingStage.FOUNDATION, "site_gate", "construction_road")
    )
    empty_scene_selected = selector.select(make_scene(DrawingStage.FOUNDATION))

    assert "foundation_tower_crane_exists" in {rule.rule_id for rule in selected}
    assert selected == empty_scene_selected


def test_other_stage_does_not_include_foundation_only_rules() -> None:
    selected = RuleScopeSelector(load_rule_set()).select(
        make_scene(DrawingStage.DECORATION, "tower_crane")
    )

    assert selected
    assert all(DrawingStage.DECORATION in rule.applicable_stages for rule in selected)
    assert not any(rule.rule_id.startswith("foundation_") for rule in selected)
