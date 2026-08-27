from construction_police.audit import DeterministicRuleExecutor
from construction_police.domain import (
    DrawingStage,
    Evidence,
    Rule,
    RuleMode,
    RuleSet,
    SceneContext,
    SceneElement,
)
from construction_police.rules import load_rule_set
from construction_police.workflow import AuditWorkflow


def make_rule(
    rule_id: str,
    *,
    mode: RuleMode,
    stage: DrawingStage = DrawingStage.FOUNDATION,
    entity: str = "site_gate",
) -> Rule:
    return Rule(
        rule_id=rule_id,
        text=f"{rule_id} 测试规则",
        score=0.2,
        entities=[entity],
        mandatory=True,
        mode=mode,
        verification_spec=(
            {"operator": "exists", "entity": entity}
            if mode is RuleMode.SIMPLE
            else None
        ),
        source="test",
        version="test",
        applicable_stages=[stage],
    )


def make_scene(*canonical_classes: str) -> SceneContext:
    return SceneContext(
        scene_id="workflow-scene",
        drawing_id="workflow-drawing",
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


class RecordingExecutor:
    def __init__(self) -> None:
        self.rule_ids: list[str] = []

    def execute(self, rule: Rule, scene: SceneContext) -> Evidence:
        self.rule_ids.append(rule.rule_id)
        return Evidence(
            tool="recording_executor",
            args={"rule_id": rule.rule_id},
            value=True,
        )


def test_rule_scope_selector_output_enters_workflow() -> None:
    foundation = make_rule("foundation-simple", mode=RuleMode.SIMPLE)
    other_stage = make_rule(
        "main-structure-simple",
        mode=RuleMode.SIMPLE,
        stage=DrawingStage.MAIN_STRUCTURE,
    )
    rule_set = RuleSet(
        rule_set_id="workflow-scope",
        name="workflow scope",
        version="test",
        rules=[foundation, other_stage],
    )
    executor = RecordingExecutor()

    state = AuditWorkflow(rule_set, simple_executor=executor).run(make_scene("site_gate"))

    assert [rule.rule_id for rule in state.rules] == [foundation.rule_id]
    assert executor.rule_ids == [foundation.rule_id]
    assert state.evidence[0].args["rule_id"] == foundation.rule_id


def test_complex_rule_never_enters_deterministic_executor() -> None:
    complex_rule = make_rule("foundation-complex", mode=RuleMode.COMPLEX)
    rule_set = RuleSet(
        rule_set_id="workflow-complex",
        name="workflow complex",
        version="test",
        rules=[complex_rule],
    )
    executor = RecordingExecutor()

    state = AuditWorkflow(rule_set, simple_executor=executor).run(make_scene("site_gate"))

    assert executor.rule_ids == []
    assert state.evidence == []
    assert state.pending_complex_rules == [complex_rule]
    assert state.rule_results == []


def test_mixed_rules_flow_and_preserve_audit_state() -> None:
    simple_gate = make_rule("simple-gate", mode=RuleMode.SIMPLE)
    complex_gate = make_rule("complex-gate", mode=RuleMode.COMPLEX)
    simple_road = make_rule("simple-road", mode=RuleMode.SIMPLE, entity="road")
    rule_set = RuleSet(
        rule_set_id="workflow-mixed",
        name="workflow mixed",
        version="test",
        rules=[simple_gate, complex_gate, simple_road],
    )
    scene = make_scene("site_gate")

    state = AuditWorkflow(
        rule_set,
        simple_executor=DeterministicRuleExecutor(),
    ).run(scene)

    assert state.scene == scene
    assert state.rules == [simple_gate, complex_gate, simple_road]
    assert [item.args["rule_id"] for item in state.evidence] == [
        simple_gate.rule_id,
        simple_road.rule_id,
    ]
    assert [item.value for item in state.evidence] == [True, False]
    assert state.pending_complex_rules == [complex_gate]
    assert state.current_rule is None
    assert state.rule_cursor == len(state.rules)
    assert state.rule_results == []
    assert state.score == 0


def test_real_foundation_rule_bundle_routes_all_simple_and_complex_rules() -> None:
    rule_set = load_rule_set()
    scene = make_scene(
        "tower_crane",
        "site_boundary",
        "construction_road",
        "site_gate",
        "road",
        "site_office",
    )

    state = AuditWorkflow(rule_set).run(scene)

    assert len(state.rules) == 12
    assert len(state.evidence) == 7
    assert len(state.pending_complex_rules) == 5
    assert {item.args["rule_id"] for item in state.evidence} == {
        rule.rule_id for rule in state.rules if rule.mode is RuleMode.SIMPLE
    }
    assert {rule.rule_id for rule in state.pending_complex_rules} == {
        rule.rule_id for rule in state.rules if rule.mode is RuleMode.COMPLEX
    }
    assert all(item.value is True for item in state.evidence)
