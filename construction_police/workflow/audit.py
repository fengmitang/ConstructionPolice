from typing import Literal, Protocol

from langgraph.graph import END, START, StateGraph

from construction_police.audit import DeterministicRuleExecutor
from construction_police.domain import AuditState, Evidence, Rule, RuleMode, RuleSet, SceneContext
from construction_police.rules import RuleScopeSelector


class SimpleRuleExecutor(Protocol):
    def execute(self, rule: Rule, scene: SceneContext) -> Evidence: ...


class AuditWorkflow:
    """Route all stage-scoped rules without making final audit judgements."""

    def __init__(
        self,
        rule_set: RuleSet,
        *,
        scope_selector: RuleScopeSelector | None = None,
        simple_executor: SimpleRuleExecutor | None = None,
    ) -> None:
        self._scope_selector = scope_selector or RuleScopeSelector(rule_set)
        self._simple_executor = simple_executor or DeterministicRuleExecutor()
        self.graph = self._build_graph()

    def run(self, scene: SceneContext) -> AuditState:
        initial = AuditState(scene=scene)
        final = self.graph.invoke(initial)
        return AuditState.model_validate(final)

    def _build_graph(self):
        builder = StateGraph(AuditState)
        builder.add_node("select_scope", self._select_scope_node)
        builder.add_node("select_rule", self._select_rule_node)
        builder.add_node("execute_simple", self._execute_simple_node)
        builder.add_node("queue_complex", self._queue_complex_node)
        builder.add_node("advance", self._advance_node)

        builder.add_edge(START, "select_scope")
        builder.add_conditional_edges(
            "select_scope",
            self._after_scope,
            {"select_rule": "select_rule", "end": END},
        )
        builder.add_conditional_edges(
            "select_rule",
            self._route_rule,
            {"simple": "execute_simple", "complex": "queue_complex"},
        )
        builder.add_edge("execute_simple", "advance")
        builder.add_edge("queue_complex", "advance")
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
            "pending_complex_rules": [],
            "evidence": [],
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
                    "mode": rule.mode.value,
                },
            ],
        }

    @staticmethod
    def _route_rule(state: AuditState) -> Literal["simple", "complex"]:
        if state.current_rule is None:
            raise RuntimeError("workflow cannot route without a current rule")
        return "simple" if state.current_rule.mode is RuleMode.SIMPLE else "complex"

    def _execute_simple_node(self, state: AuditState) -> dict[str, object]:
        if state.current_rule is None:
            raise RuntimeError("workflow cannot execute without a current rule")
        evidence = self._simple_executor.execute(state.current_rule, state.scene)
        return {
            "evidence": [*state.evidence, evidence],
            "trace": [
                *state.trace,
                {
                    "node": "execute_simple",
                    "rule_id": state.current_rule.rule_id,
                },
            ],
        }

    @staticmethod
    def _queue_complex_node(state: AuditState) -> dict[str, object]:
        if state.current_rule is None:
            raise RuntimeError("workflow cannot queue without a current rule")
        return {
            "pending_complex_rules": [*state.pending_complex_rules, state.current_rule],
            "trace": [
                *state.trace,
                {
                    "node": "queue_complex",
                    "rule_id": state.current_rule.rule_id,
                    "route": "complex_pending",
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
