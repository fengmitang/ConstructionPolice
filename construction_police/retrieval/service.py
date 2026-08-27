import math
from collections.abc import Sequence
from typing import Protocol

from construction_police.domain import Rule, RuleSet, SceneContext
from construction_police.retrieval.bm25 import BM25Retriever
from construction_police.retrieval.dense import DenseRetriever
from construction_police.retrieval.fusion import FusedRule, reciprocal_rank_fusion
from construction_police.retrieval.models import (
    RetrievalMethod,
    RetrievedRule,
    RuleRetrievalConfig,
    RuleRetrievalResult,
    ScoredRule,
)
from construction_police.retrieval.text import build_rule_search_text, build_scene_query
from construction_police.semantics import DomainTermCatalog


class SparseRetriever(Protocol):
    def rank(self, query: str, rules: Sequence[Rule], *, limit: int) -> list[ScoredRule]: ...


class RuleReranker(Protocol):
    def rerank(self, query: str, rules: Sequence[Rule]) -> Sequence[float]: ...


class HybridRuleRetriever:
    """Supplemental semantic retrieval; it does not define the required audit scope."""

    def __init__(
        self,
        rule_set: RuleSet,
        term_catalog: DomainTermCatalog,
        dense_retriever: DenseRetriever,
        *,
        sparse_retriever: SparseRetriever | None = None,
        reranker: RuleReranker | None = None,
        config: RuleRetrievalConfig | None = None,
    ) -> None:
        self._rule_set = rule_set
        self._term_catalog = term_catalog
        self._dense = dense_retriever
        self._sparse = sparse_retriever or BM25Retriever(
            lambda rule: build_rule_search_text(rule, term_catalog)
        )
        self._reranker = reranker
        self._config = config or RuleRetrievalConfig()

    def retrieve(self, scene: SceneContext) -> RuleRetrievalResult:
        stage_rules = [
            rule for rule in self._rule_set.rules if scene.stage in rule.applicable_stages
        ]
        query = build_scene_query(scene, self._term_catalog)
        dense, dense_error = self._safe_rank(
            self._dense,
            query,
            stage_rules,
            limit=self._config.dense_top_k,
        )
        sparse, sparse_error = self._safe_rank(
            self._sparse,
            query,
            stage_rules,
            limit=self._config.sparse_top_k,
        )
        fused = reciprocal_rank_fusion(
            dense,
            sparse,
            k=self._config.rrf_k,
            limit=self._config.fusion_top_k,
        )
        selected, rerank_error = self._rerank(query, fused, stage_rules)
        items = self._restore_rules(selected, stage_rules)
        self._inject_mandatory(items, stage_rules)
        return RuleRetrievalResult(
            query=query,
            stage=scene.stage,
            rules=items,
            dense_error=dense_error,
            sparse_error=sparse_error,
            rerank_error=rerank_error,
        )

    @staticmethod
    def _safe_rank(
        retriever: DenseRetriever | SparseRetriever,
        query: str,
        rules: Sequence[Rule],
        *,
        limit: int,
    ) -> tuple[list[ScoredRule], str | None]:
        try:
            return retriever.rank(query, rules, limit=limit), None
        except Exception as exc:
            return [], f"{type(exc).__name__}: {exc}"[:1000]

    def _rerank(
        self,
        query: str,
        fused: list[FusedRule],
        rules: Sequence[Rule],
    ) -> tuple[list[tuple[FusedRule, float | None]], str | None]:
        limited = fused[: self._config.final_top_k]
        if self._reranker is None or not fused:
            return [(item, None) for item in limited], None

        rule_by_id = {rule.rule_id: rule for rule in rules}
        rerank_rules = [rule_by_id[item.rule_id] for item in fused]
        try:
            scores = [float(score) for score in self._reranker.rerank(query, rerank_rules)]
            if len(scores) != len(fused):
                raise ValueError("reranker returned an unexpected score count")
            if any(not math.isfinite(score) for score in scores):
                raise ValueError("reranker returned a non-finite score")
            ranked = sorted(
                zip(fused, scores, strict=True),
                key=lambda item: (-item[1], item[0].rule_id),
            )
            return ranked[: self._config.final_top_k], None
        except Exception as exc:
            return [(item, None) for item in limited], f"{type(exc).__name__}: {exc}"[:1000]

    @staticmethod
    def _restore_rules(
        ranked: Sequence[tuple[FusedRule, float | None]],
        rules: Sequence[Rule],
    ) -> list[RetrievedRule]:
        rule_by_id = {rule.rule_id: rule for rule in rules}
        return [
            RetrievedRule(
                rule=rule_by_id[item.rule_id],
                methods=list(item.methods),
                dense_rank=item.dense_rank,
                dense_score=item.dense_score,
                sparse_rank=item.sparse_rank,
                sparse_score=item.sparse_score,
                rrf_score=item.rrf_score,
                rerank_score=rerank_score,
            )
            for item, rerank_score in ranked
        ]

    @staticmethod
    def _inject_mandatory(items: list[RetrievedRule], stage_rules: Sequence[Rule]) -> None:
        """Prevent mandatory Rules in this supplemental candidate pool from being dropped."""
        present = {item.rule.rule_id for item in items}
        for rule in stage_rules:
            if not rule.mandatory or rule.rule_id in present:
                continue
            items.append(
                RetrievedRule(
                    rule=rule,
                    methods=[RetrievalMethod.MANDATORY],
                    rrf_score=0,
                    mandatory_injected=True,
                )
            )
            present.add(rule.rule_id)
