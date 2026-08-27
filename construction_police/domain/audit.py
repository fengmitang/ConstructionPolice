from datetime import UTC, datetime
from enum import StrEnum

from pydantic import Field, JsonValue, model_validator

from construction_police.domain.common import DomainModel, Identifier, NonEmptyText
from construction_police.domain.knowledge import Rule
from construction_police.domain.scene import SceneContext
from construction_police.domain.semantics import SemanticMapping


class ReviewStatus(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    NEED_REVIEW = "NEED_REVIEW"
    ERROR = "ERROR"


class ReviewerDecision(StrEnum):
    ACCEPT = "ACCEPT"
    RE_AUDIT = "RE_AUDIT"
    NEED_REVIEW = "NEED_REVIEW"


class AuditLifecycleStatus(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class Verifiability(StrEnum):
    VERIFIABLE = "VERIFIABLE"
    NEED_MORE_DATA = "NEED_MORE_DATA"
    UNVERIFIABLE = "UNVERIFIABLE"


class AuditTask(DomainModel):
    task_id: Identifier
    drawing_id: Identifier
    rule_set_id: Identifier
    status: AuditLifecycleStatus = AuditLifecycleStatus.PENDING
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ToolStep(DomainModel):
    step_id: int = Field(ge=1)
    tool: Identifier
    args: dict[str, JsonValue] = Field(default_factory=dict)
    purpose: NonEmptyText


class AuditPlan(DomainModel):
    rule_id: Identifier
    predicate: NonEmptyText
    involved_entities: list[Identifier] = Field(default_factory=list)
    required_evidence: list[NonEmptyText] = Field(default_factory=list)
    tool_steps: list[ToolStep] = Field(default_factory=list)
    verifiability: Verifiability
    missing_capabilities: list[Identifier] = Field(default_factory=list)
    reason: NonEmptyText


class Evidence(DomainModel):
    tool: Identifier
    args: dict[str, JsonValue] = Field(default_factory=dict)
    value: JsonValue = None
    verifiability: Verifiability = Verifiability.VERIFIABLE
    element_ids: list[Identifier] = Field(default_factory=list)
    raw_values: dict[str, JsonValue] = Field(default_factory=dict)
    missing_capabilities: list[Identifier] = Field(default_factory=list)
    error: str | None = None


class RuleResult(DomainModel):
    rule_id: Identifier
    status: ReviewStatus
    deduction: float = Field(default=0, ge=0, allow_inf_nan=False)
    evidence: list[Evidence] = Field(default_factory=list)
    reason: NonEmptyText
    review_status: ReviewerDecision | None = None

    @model_validator(mode="after")
    def validate_deduction(self) -> "RuleResult":
        if self.status is not ReviewStatus.FAIL and self.deduction != 0:
            raise ValueError("only FAIL results may carry a deduction")
        return self


class AuditRun(DomainModel):
    run_id: Identifier
    task_id: Identifier
    status: AuditLifecycleStatus
    started_at: datetime
    completed_at: datetime | None = None
    rule_results: list[RuleResult] = Field(default_factory=list)
    score: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    error: str | None = None

    @model_validator(mode="after")
    def validate_timeline(self) -> "AuditRun":
        if self.completed_at is not None and self.completed_at < self.started_at:
            raise ValueError("completed_at cannot be earlier than started_at")
        return self


class AuditState(DomainModel):
    scene: SceneContext
    rules: list[Rule] = Field(default_factory=list)
    rule_cursor: int = Field(default=0, ge=0)
    alignments: list[SemanticMapping] = Field(default_factory=list)
    current_rule: Rule | None = None
    pending_complex_rules: list[Rule] = Field(default_factory=list)
    audit_plan: AuditPlan | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    review_result: ReviewerDecision | None = None
    rule_results: list[RuleResult] = Field(default_factory=list)
    score: float = Field(default=0, ge=0, allow_inf_nan=False)
    trace: list[dict[str, JsonValue]] = Field(default_factory=list)
