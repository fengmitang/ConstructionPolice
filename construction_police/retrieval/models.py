from dataclasses import dataclass
from enum import StrEnum

from pydantic import Field, model_validator

from construction_police.domain import DrawingStage, Rule
from construction_police.domain.common import DomainModel, Identifier, NonEmptyText


class RetrievalMethod(StrEnum):
    DENSE = "DENSE"
    BM25 = "BM25"
    MANDATORY = "MANDATORY"


class RetrievedRule(DomainModel):
    rule: Rule
    methods: list[RetrievalMethod] = Field(min_length=1)
    dense_rank: int | None = Field(default=None, ge=1)
    dense_score: float | None = Field(default=None, allow_inf_nan=False)
    sparse_rank: int | None = Field(default=None, ge=1)
    sparse_score: float | None = Field(default=None, allow_inf_nan=False)
    rrf_score: float = Field(ge=0, allow_inf_nan=False)
    rerank_score: float | None = Field(default=None, allow_inf_nan=False)
    mandatory_injected: bool = False

    @model_validator(mode="after")
    def validate_trace(self) -> "RetrievedRule":
        if len(self.methods) != len(set(self.methods)):
            raise ValueError("retrieval methods must be unique")
        if (self.dense_rank is None) != (self.dense_score is None):
            raise ValueError("dense rank and score must be provided together")
        if (self.sparse_rank is None) != (self.sparse_score is None):
            raise ValueError("sparse rank and score must be provided together")
        if self.mandatory_injected != (RetrievalMethod.MANDATORY in self.methods):
            raise ValueError("mandatory injection flag must match retrieval methods")
        return self


class RuleRetrievalResult(DomainModel):
    query: NonEmptyText
    stage: DrawingStage
    rules: list[RetrievedRule] = Field(default_factory=list)
    dense_error: str | None = None
    sparse_error: str | None = None
    rerank_error: str | None = None


class ScoredRule(DomainModel):
    rule_id: Identifier
    score: float = Field(allow_inf_nan=False)


@dataclass(frozen=True, slots=True)
class RuleRetrievalConfig:
    dense_top_k: int = 8
    sparse_top_k: int = 8
    fusion_top_k: int = 8
    final_top_k: int = 6
    rrf_k: int = 60

    def __post_init__(self) -> None:
        for name in ("dense_top_k", "sparse_top_k", "fusion_top_k", "final_top_k", "rrf_k"):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} must be greater than zero")
