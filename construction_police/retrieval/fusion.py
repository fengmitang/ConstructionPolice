from collections.abc import Sequence
from dataclasses import dataclass

from construction_police.retrieval.models import RetrievalMethod, ScoredRule


@dataclass(frozen=True, slots=True)
class FusedRule:
    rule_id: str
    methods: tuple[RetrievalMethod, ...]
    rrf_score: float
    dense_rank: int | None = None
    dense_score: float | None = None
    sparse_rank: int | None = None
    sparse_score: float | None = None


def reciprocal_rank_fusion(
    dense: Sequence[ScoredRule],
    sparse: Sequence[ScoredRule],
    *,
    k: int = 60,
    limit: int | None = None,
) -> list[FusedRule]:
    if k <= 0:
        raise ValueError("RRF k must be greater than zero")
    traces: dict[str, dict[str, int | float]] = {}
    for name, ranked in (("dense", dense), ("sparse", sparse)):
        for rank, item in enumerate(ranked, start=1):
            trace = traces.setdefault(item.rule_id, {"rrf_score": 0.0})
            trace["rrf_score"] = float(trace["rrf_score"]) + 1 / (k + rank)
            trace[f"{name}_rank"] = rank
            trace[f"{name}_score"] = item.score

    fused: list[FusedRule] = []
    for rule_id, trace in traces.items():
        methods: list[RetrievalMethod] = []
        if "dense_rank" in trace:
            methods.append(RetrievalMethod.DENSE)
        if "sparse_rank" in trace:
            methods.append(RetrievalMethod.BM25)
        fused.append(
            FusedRule(
                rule_id=rule_id,
                methods=tuple(methods),
                rrf_score=float(trace["rrf_score"]),
                dense_rank=_optional_int(trace.get("dense_rank")),
                dense_score=_optional_float(trace.get("dense_score")),
                sparse_rank=_optional_int(trace.get("sparse_rank")),
                sparse_score=_optional_float(trace.get("sparse_score")),
            )
        )
    ranked_fused = sorted(fused, key=lambda item: (-item.rrf_score, item.rule_id))
    return ranked_fused if limit is None else ranked_fused[:limit]


def _optional_int(value: int | float | None) -> int | None:
    return int(value) if value is not None else None


def _optional_float(value: int | float | None) -> float | None:
    return float(value) if value is not None else None
