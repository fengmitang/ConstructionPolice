from typing import Any

from pydantic import ValidationError

from construction_police.domain import (
    Evidence,
    Rule,
    RuleMode,
    SceneContext,
    Verifiability,
    VerificationOperator,
    VerificationSpec,
)


class DeterministicRuleExecutor:
    """Execute the small deterministic verification contract against a scene."""

    tool_name = "deterministic_rule_executor"

    def execute(self, rule: Rule, scene: SceneContext) -> Evidence:
        if rule.mode is not RuleMode.SIMPLE or rule.verification_spec is None:
            return self._unverifiable(
                rule_id=rule.rule_id,
                error="rule does not provide an executable SIMPLE verification_spec",
            )
        return self.execute_spec(rule.verification_spec, scene, rule_id=rule.rule_id)

    def execute_spec(
        self,
        spec: VerificationSpec | dict[str, Any] | object,
        scene: SceneContext,
        *,
        rule_id: str | None = None,
    ) -> Evidence:
        try:
            validated_spec = (
                spec if isinstance(spec, VerificationSpec) else VerificationSpec.model_validate(spec)
            )
        except (ValidationError, TypeError, ValueError) as exc:
            return self._unverifiable(
                rule_id=rule_id,
                error=f"invalid or unsupported verification_spec: {exc}",
            )

        matching_elements = [
            element
            for element in scene.elements
            if element.canonical_class == validated_spec.entity
        ]
        observed_count = len(matching_elements)

        if validated_spec.operator is VerificationOperator.EXISTS:
            passed = observed_count > 0
            condition: dict[str, Any] = {"operator": "exists", "minimum": 1}
        elif validated_spec.operator is VerificationOperator.COUNT:
            minimum = validated_spec.minimum
            if minimum is None:  # Defensive boundary for non-Pydantic callers.
                return self._unverifiable(
                    rule_id=rule_id,
                    error="count verification_spec requires minimum",
                )
            passed = observed_count >= minimum
            condition = {"operator": "count", "minimum": minimum}
        else:  # pragma: no cover - protects the executor from future schema additions.
            return self._unverifiable(
                rule_id=rule_id,
                error=f"unsupported verification operator: {validated_spec.operator}",
            )

        args: dict[str, Any] = {
            "operator": validated_spec.operator.value,
            "entity": validated_spec.entity,
        }
        if validated_spec.minimum is not None:
            args["minimum"] = validated_spec.minimum
        if rule_id is not None:
            args["rule_id"] = rule_id

        return Evidence(
            tool=self.tool_name,
            args=args,
            value=passed,
            verifiability=Verifiability.VERIFIABLE,
            element_ids=[element.element_id for element in matching_elements],
            raw_values={
                "observed_count": observed_count,
                "condition": condition,
            },
        )

    def _unverifiable(self, *, rule_id: str | None, error: str) -> Evidence:
        args: dict[str, Any] = {}
        if rule_id is not None:
            args["rule_id"] = rule_id
        return Evidence(
            tool=self.tool_name,
            args=args,
            value=None,
            verifiability=Verifiability.UNVERIFIABLE,
            error=error,
        )
