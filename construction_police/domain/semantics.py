from enum import StrEnum

from pydantic import Field, model_validator

from construction_police.domain.common import DomainModel, Identifier, NonEmptyText


class AlignmentMethod(StrEnum):
    EXACT = "EXACT"
    CV_LABEL = "CV_LABEL"
    ALIAS = "ALIAS"
    EMBEDDING = "EMBEDDING"
    LLM = "LLM"
    UNRESOLVED = "UNRESOLVED"


class DomainTerm(DomainModel):
    canonical_id: Identifier
    canonical_name: NonEmptyText
    aliases: list[NonEmptyText] = Field(default_factory=list)
    cv_labels: list[NonEmptyText] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_unique_expressions(self) -> "DomainTerm":
        if len(self.aliases) != len(set(self.aliases)):
            raise ValueError("aliases must be unique")
        if len(self.cv_labels) != len(set(self.cv_labels)):
            raise ValueError("cv labels must be unique")
        return self


class SemanticMapping(DomainModel):
    raw_label: NonEmptyText
    canonical_id: Identifier | None = None
    method: AlignmentMethod
    confidence: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)
    candidate_ids: list[Identifier] = Field(default_factory=list)
    reason: str | None = None

    @model_validator(mode="after")
    def validate_resolution(self) -> "SemanticMapping":
        if self.method is AlignmentMethod.UNRESOLVED and self.canonical_id is not None:
            raise ValueError("unresolved mappings cannot have a canonical id")
        if self.method is not AlignmentMethod.UNRESOLVED and self.canonical_id is None:
            raise ValueError("resolved mappings require a canonical id")
        if len(self.candidate_ids) != len(set(self.candidate_ids)):
            raise ValueError("candidate ids must be unique")
        return self
