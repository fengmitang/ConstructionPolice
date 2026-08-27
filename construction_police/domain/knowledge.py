from pydantic import Field, model_validator

from construction_police.domain.common import DomainModel, Identifier, NonEmptyText
from construction_police.domain.stages import DrawingStage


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
