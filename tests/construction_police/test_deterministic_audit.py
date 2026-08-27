from construction_police.audit import DeterministicRuleExecutor
from construction_police.domain import (
    DrawingStage,
    Rule,
    RuleMode,
    SceneContext,
    SceneElement,
    Verifiability,
)
from construction_police.rules import load_rule_set


def make_scene(*canonical_classes: str) -> SceneContext:
    return SceneContext(
        scene_id="scene-audit",
        drawing_id="drawing-audit",
        stage=DrawingStage.FOUNDATION,
        elements=[
            SceneElement(
                element_id=f"element-{index}",
                raw_label=canonical_class,
                canonical_class=canonical_class,
            )
            for index, canonical_class in enumerate(canonical_classes, start=1)
        ],
    )


def make_rule(
    *, operator: str = "exists", entity: str = "site_gate", minimum: int | None = None
) -> Rule:
    spec: dict[str, object] = {"operator": operator, "entity": entity}
    if minimum is not None:
        spec["minimum"] = minimum
    return Rule(
        rule_id=f"test-{operator}-{entity}",
        text="测试规则",
        score=0.2,
        entities=[entity],
        mandatory=True,
        mode=RuleMode.SIMPLE,
        verification_spec=spec,
        source="test",
        version="test",
        applicable_stages=[DrawingStage.FOUNDATION],
    )


def test_exists_passes_and_preserves_observed_fact_and_condition() -> None:
    evidence = DeterministicRuleExecutor().execute(
        make_rule(), make_scene("site_gate", "road")
    )

    assert evidence.value is True
    assert evidence.verifiability is Verifiability.VERIFIABLE
    assert evidence.element_ids == ["element-1"]
    assert evidence.raw_values == {
        "observed_count": 1,
        "condition": {"operator": "exists", "minimum": 1},
    }


def test_exists_reports_missing_entity_as_failed_verification() -> None:
    evidence = DeterministicRuleExecutor().execute(make_rule(), make_scene("road"))

    assert evidence.value is False
    assert evidence.raw_values["observed_count"] == 0
    assert evidence.element_ids == []
    assert evidence.error is None


def test_count_meets_minimum_and_counts_multiple_same_class_elements() -> None:
    evidence = DeterministicRuleExecutor().execute(
        make_rule(operator="count", minimum=2),
        make_scene("site_gate", "site_gate", "road"),
    )

    assert evidence.value is True
    assert evidence.element_ids == ["element-1", "element-2"]
    assert evidence.raw_values == {
        "observed_count": 2,
        "condition": {"operator": "count", "minimum": 2},
    }


def test_count_below_minimum_fails_verification() -> None:
    evidence = DeterministicRuleExecutor().execute(
        make_rule(operator="count", minimum=2), make_scene("site_gate")
    )

    assert evidence.value is False
    assert evidence.raw_values["observed_count"] == 1


def test_invalid_or_unsupported_spec_is_explicitly_unverifiable() -> None:
    evidence = DeterministicRuleExecutor().execute_spec(
        {"operator": "contains", "entity": "site_gate"}, make_scene("site_gate")
    )

    assert evidence.value is None
    assert evidence.verifiability is Verifiability.UNVERIFIABLE
    assert evidence.error is not None
    assert "invalid or unsupported verification_spec" in evidence.error


def test_complex_rule_is_explicitly_unverifiable() -> None:
    rule = Rule(
        rule_id="complex-rule",
        text="空间关系测试规则",
        score=0.2,
        entities=["site_gate", "road"],
        mandatory=True,
        mode=RuleMode.COMPLEX,
        source="test",
        version="test",
        applicable_stages=[DrawingStage.FOUNDATION],
    )

    evidence = DeterministicRuleExecutor().execute(rule, make_scene("site_gate", "road"))

    assert evidence.value is None
    assert evidence.verifiability is Verifiability.UNVERIFIABLE
    assert evidence.error == "rule does not provide an executable SIMPLE verification_spec"


def test_all_current_simple_rules_use_the_same_executor() -> None:
    rule_set = load_rule_set()
    simple_rules = [rule for rule in rule_set.rules if rule.mode is RuleMode.SIMPLE]
    scene = make_scene(*(rule.verification_spec.entity for rule in simple_rules))
    executor = DeterministicRuleExecutor()

    evidence = [executor.execute(rule, scene) for rule in simple_rules]

    assert len(simple_rules) == 7
    assert all(item.verifiability is Verifiability.VERIFIABLE for item in evidence)
    assert all(item.error is None for item in evidence)
