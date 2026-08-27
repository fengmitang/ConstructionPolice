from enum import StrEnum

from pydantic import Field, model_validator

from construction_police.domain.common import DomainModel, Identifier, NonEmptyText
from construction_police.domain.stages import DrawingStage


class RuleMode(StrEnum):
    SIMPLE = "SIMPLE"
    COMPLEX = "COMPLEX"


class VerificationOperator(StrEnum):
    EXISTS = "exists"
    COUNT = "count"


class VerificationSpec(DomainModel):
    operator: VerificationOperator
    entity: Identifier
    minimum: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_operator_fields(self) -> "VerificationSpec":
        if self.operator is VerificationOperator.EXISTS and self.minimum is not None:
            raise ValueError("exists verification must not define minimum")
        if self.operator is VerificationOperator.COUNT and self.minimum is None:
            raise ValueError("count verification requires minimum")
        return self


class RegulationDocument(DomainModel):
    document_id: Identifier
    title: NonEmptyText
    source: NonEmptyText
    version: NonEmptyText
    content: str | None = None


class Rule(DomainModel):
    rule_id: Identifier
    text: NonEmptyText
    score: float = Field(ge=0, allow_inf_nan=False)
    entities: list[Identifier] = Field(default_factory=list)
    mandatory: bool = False
    mode: RuleMode
    verification_spec: VerificationSpec | None = None
    source: NonEmptyText
    version: NonEmptyText
    document_id: Identifier | None = None
    applicable_stages: list[DrawingStage] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_stages(self) -> "Rule":
        if len(self.applicable_stages) != len(set(self.applicable_stages)):
            raise ValueError("applicable stages must be unique")
        if len(self.entities) != len(set(self.entities)):
            raise ValueError("entities must be unique")
        if self.mode is RuleMode.SIMPLE and self.verification_spec is None:
            raise ValueError("SIMPLE rule requires verification_spec")
        if self.mode is RuleMode.COMPLEX and self.verification_spec is not None:
            raise ValueError("COMPLEX rule must not define verification_spec")
        if (
            self.verification_spec is not None
            and self.verification_spec.entity not in self.entities
        ):
            raise ValueError("verification entity must be listed in rule entities")
        return self


class RuleSet(DomainModel):
    rule_set_id: Identifier
    name: NonEmptyText
    version: NonEmptyText
    rules: list[Rule] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_rules(self) -> "RuleSet":
        rule_ids = [rule.rule_id for rule in self.rules]
        if len(rule_ids) != len(set(rule_ids)):
            raise ValueError("rule ids must be unique within a rule set")
        return self
