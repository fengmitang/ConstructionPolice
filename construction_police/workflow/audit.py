from typing import Literal

from langgraph.graph import END, START, StateGraph

from construction_police.domain import AuditState, RuleSet, SceneContext
from construction_police.rules import RuleScopeSelector


class AuditWorkflow:
    """Traverse every stage-scoped Rule through one shared workflow path."""

    def __init__(
        self,
        rule_set: RuleSet,
        *,
        scope_selector: RuleScopeSelector | None = None,
    ) -> None:
        self._scope_selector = scope_selector or RuleScopeSelector(rule_set)
        self.graph = self._build_graph()

    def run(self, scene: SceneContext) -> AuditState:
        initial = AuditState(scene=scene)
        final = self.graph.invoke(initial)
        return AuditState.model_validate(final)

    def _build_graph(self):
        builder = StateGraph(AuditState)
        builder.add_node("select_scope", self._select_scope_node)
        builder.add_node("select_rule", self._select_rule_node)
        builder.add_node("advance", self._advance_node)

        builder.add_edge(START, "select_scope")
        builder.add_conditional_edges(
            "select_scope",
            self._after_scope,
            {"select_rule": "select_rule", "end": END},
        )
        builder.add_edge("select_rule", "advance")
        builder.add_conditional_edges(
            "advance",
            self._after_advance,
            {"select_rule": "select_rule", "end": END},
        )
        return builder.compile()

    def _select_scope_node(self, state: AuditState) -> dict[str, object]:
        rules = self._scope_selector.select(state.scene)
        return {
            "rules": rules,
            "rule_cursor": 0,
            "current_rule": None,
            "trace": [
                *state.trace,
                {
                    "node": "select_scope",
                    "stage": state.scene.stage.value,
                    "rule_count": len(rules),
                },
            ],
        }

    @staticmethod
    def _after_scope(state: AuditState) -> Literal["select_rule", "end"]:
        return "select_rule" if state.rules else "end"

    @staticmethod
    def _select_rule_node(state: AuditState) -> dict[str, object]:
        rule = state.rules[state.rule_cursor]
        return {
            "current_rule": rule,
            "trace": [
                *state.trace,
                {
                    "node": "select_rule",
                    "rule_id": rule.rule_id,
                },
            ],
        }

    @staticmethod
    def _advance_node(state: AuditState) -> dict[str, object]:
        return {
            "rule_cursor": state.rule_cursor + 1,
            "current_rule": None,
        }

    @staticmethod
    def _after_advance(state: AuditState) -> Literal["select_rule", "end"]:
        return "select_rule" if state.rule_cursor < len(state.rules) else "end"
