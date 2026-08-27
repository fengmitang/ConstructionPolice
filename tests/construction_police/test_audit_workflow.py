from construction_police.domain import DrawingStage, Rule, RuleSet, SceneContext
from construction_police.rules import load_rule_set
from construction_police.workflow import AuditWorkflow


def make_rule(
    rule_id: str,
    *,
    stage: DrawingStage = DrawingStage.FOUNDATION,
) -> Rule:
    return Rule(
        rule_id=rule_id,
        text=f"{rule_id} 测试规则",
        score=0.2,
        entities=["site_gate"],
        mandatory=True,
        source="test",
        version="test",
        applicable_stages=[stage],
    )


def make_scene(stage: DrawingStage = DrawingStage.FOUNDATION) -> SceneContext:
    return SceneContext(
        scene_id="workflow-scene",
        drawing_id="workflow-drawing",
        stage=stage,
    )


def test_rule_scope_selector_is_the_only_required_rule_entry() -> None:
    foundation = make_rule("foundation-rule")
    other_stage = make_rule(
        "main-structure-rule",
        stage=DrawingStage.MAIN_STRUCTURE,
    )
    rule_set = RuleSet(
        rule_set_id="workflow-scope",
        name="workflow scope",
        version="test",
        rules=[foundation, other_stage],
    )

    state = AuditWorkflow(rule_set).run(make_scene())

    assert state.rules == [foundation]
    assert state.rule_cursor == 1
    assert state.current_rule is None


def test_all_scoped_rules_follow_one_path_in_rule_set_order() -> None:
    rules = [
        make_rule("first-rule"),
        make_rule("second-rule"),
        make_rule("third-rule"),
    ]
    rule_set = RuleSet(
        rule_set_id="workflow-order",
        name="workflow order",
        version="test",
        rules=rules,
    )

    state = AuditWorkflow(rule_set).run(make_scene())

    assert state.rules == rules
    assert state.rule_cursor == len(rules)
    assert state.current_rule is None
    assert [event["node"] for event in state.trace] == [
        "select_scope",
        "select_rule",
        "select_rule",
        "select_rule",
    ]
    assert [
        event["rule_id"]
        for event in state.trace
        if event["node"] == "select_rule"
    ] == [rule.rule_id for rule in rules]
    assert all("mode" not in event and "route" not in event for event in state.trace)


def test_workflow_does_not_fabricate_audit_outputs() -> None:
    rule = make_rule("foundation-rule")
    rule_set = RuleSet(
        rule_set_id="workflow-no-output",
        name="workflow no output",
        version="test",
        rules=[rule],
    )

    state = AuditWorkflow(rule_set).run(make_scene())

    assert state.audit_plan is None
    assert state.evidence == []
    assert state.rule_results == []
    assert state.score == 0


def test_real_foundation_bundle_traverses_all_twelve_rules_in_order() -> None:
    rule_set = load_rule_set()

    state = AuditWorkflow(rule_set).run(make_scene())

    assert len(state.rules) == 12
    assert state.rules == rule_set.rules
    assert state.rule_cursor == 12
    assert [
        event["rule_id"]
        for event in state.trace
        if event["node"] == "select_rule"
    ] == [rule.rule_id for rule in rule_set.rules]
    assert state.evidence == []
    assert state.rule_results == []


def test_non_foundation_stage_excludes_foundation_only_rules() -> None:
    rule_set = load_rule_set()

    state = AuditWorkflow(rule_set).run(make_scene(DrawingStage.MAIN_STRUCTURE))

    assert len(state.rules) == 4
    assert all(
        DrawingStage.MAIN_STRUCTURE in rule.applicable_stages
        for rule in state.rules
    )
    assert all(not rule.rule_id.startswith("foundation_") for rule in state.rules)
