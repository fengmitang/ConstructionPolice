from construction_police.domain import Rule, RuleSet, SceneContext


class RuleScopeSelector:
    """Select every Rule required by the drawing stage, independent of scene contents."""

    def __init__(self, rule_set: RuleSet) -> None:
        self._rule_set = rule_set

    def select(self, scene: SceneContext) -> list[Rule]:
        return [
            rule
            for rule in self._rule_set.rules
            if scene.stage in rule.applicable_stages
        ]
