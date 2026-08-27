import asyncio
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from construction_police.core.config import Settings, get_settings
from construction_police.domain import (
    AlignmentMethod,
    DomainTerm,
    SceneContext,
    SemanticMapping,
)
from construction_police.semantics.catalog import DomainTermCatalog
from construction_police.semantics.text import build_term_search_text


class EmbeddingProvider(Protocol):
    def encode_dense(
        self,
        texts: list[str],
        *,
        batch_size: int = 4,
        max_length: int = 512,
    ) -> list[list[float]]: ...


class LLMTermSelector(Protocol):
    async def select_term(
        self,
        raw_label: str,
        candidates: Sequence[DomainTerm],
    ) -> str | None: ...


@dataclass(frozen=True)
class ScoredTerm:
    term: DomainTerm
    score: float


class SemanticAligner:
    def __init__(
        self,
        catalog: DomainTermCatalog,
        *,
        embedding_provider: EmbeddingProvider | None = None,
        llm_selector: LLMTermSelector | None = None,
        embedding_threshold: float = 0.8,
        candidate_limit: int = 5,
    ) -> None:
        if not 0 <= embedding_threshold <= 1:
            raise ValueError("embedding_threshold must be between 0 and 1")
        if candidate_limit < 1:
            raise ValueError("candidate_limit must be positive")
        self.catalog = catalog
        self.embedding_provider = embedding_provider
        self.llm_selector = llm_selector
        self.embedding_threshold = embedding_threshold
        self.candidate_limit = candidate_limit

    @classmethod
    def from_settings(
        cls,
        catalog: DomainTermCatalog,
        *,
        settings: Settings | None = None,
        embedding_provider: EmbeddingProvider | None = None,
        llm_selector: LLMTermSelector | None = None,
        candidate_limit: int = 5,
    ) -> "SemanticAligner":
        resolved_settings = settings or get_settings()
        return cls(
            catalog,
            embedding_provider=embedding_provider,
            llm_selector=llm_selector,
            embedding_threshold=resolved_settings.alignment_threshold,
            candidate_limit=candidate_limit,
        )

    async def align(self, raw_label: str) -> SemanticMapping:
        value = raw_label.strip()
        if not value:
            raise ValueError("raw_label cannot be empty")

        for method, lookup in (
            (AlignmentMethod.EXACT, self.catalog.canonical_match),
            (AlignmentMethod.CV_LABEL, self.catalog.cv_label_match),
            (AlignmentMethod.ALIAS, self.catalog.alias_match),
        ):
            term = lookup(value)
            if term is not None:
                return self._resolved(value, term, method, confidence=1.0)

        scored_terms: list[ScoredTerm] = []
        external_errors: list[str] = []
        if self.embedding_provider is not None:
            try:
                scored_terms = await asyncio.to_thread(self._embedding_candidates, value)
            except Exception as exc:
                external_errors.append(f"embedding:{type(exc).__name__}")
            if scored_terms and scored_terms[0].score >= self.embedding_threshold:
                best = scored_terms[0]
                return self._resolved(
                    value,
                    best.term,
                    AlignmentMethod.EMBEDDING,
                    confidence=best.score,
                    candidate_ids=[item.term.canonical_id for item in scored_terms],
                )

        llm_candidates = (
            [item.term for item in scored_terms]
            if scored_terms
            else list(self.catalog.terms)
        )
        if self.llm_selector is not None:
            try:
                selected_id = await self.llm_selector.select_term(value, llm_candidates)
            except Exception as exc:
                external_errors.append(f"llm:{type(exc).__name__}")
            else:
                allowed = {term.canonical_id: term for term in llm_candidates}
                if selected_id in allowed:
                    return self._resolved(
                        value,
                        allowed[selected_id],
                        AlignmentMethod.LLM,
                        confidence=None,
                        candidate_ids=list(allowed),
                    )
                if selected_id is not None:
                    external_errors.append("llm:out_of_taxonomy")

        candidate_ids = [item.term.canonical_id for item in scored_terms]
        reason = "no semantic match"
        if external_errors:
            reason = f"{reason}; {'; '.join(external_errors)}"
        return SemanticMapping(
            raw_label=value,
            canonical_id=None,
            method=AlignmentMethod.UNRESOLVED,
            confidence=scored_terms[0].score if scored_terms else None,
            candidate_ids=candidate_ids,
            reason=reason,
        )

    async def align_scene(
        self,
        scene: SceneContext,
    ) -> tuple[SceneContext, list[SemanticMapping]]:
        mappings: list[SemanticMapping] = []
        elements = []
        for element in scene.elements:
            mapping = await self.align(element.raw_label)
            mappings.append(mapping)
            elements.append(
                element.model_copy(update={"canonical_class": mapping.canonical_id})
            )
        return scene.model_copy(update={"elements": elements}), mappings

    def _embedding_candidates(self, raw_label: str) -> list[ScoredTerm]:
        assert self.embedding_provider is not None
        terms = list(self.catalog.terms)
        vectors = self.embedding_provider.encode_dense(
            [raw_label, *[build_term_search_text(term) for term in terms]],
            batch_size=4,
            max_length=512,
        )
        if len(vectors) != len(terms) + 1:
            raise ValueError("embedding provider returned an unexpected vector count")
        query_vector = vectors[0]
        scored = [
            ScoredTerm(term=term, score=self._cosine(query_vector, vector))
            for term, vector in zip(terms, vectors[1:], strict=True)
        ]
        scored.sort(key=lambda item: (-item.score, item.term.canonical_id))
        return scored[: self.candidate_limit]

    @staticmethod
    def _cosine(left: list[float], right: list[float]) -> float:
        if not left or len(left) != len(right):
            raise ValueError("embedding vectors must be non-empty and have equal dimensions")
        dot = sum(a * b for a, b in zip(left, right, strict=True))
        left_norm = math.sqrt(sum(value * value for value in left))
        right_norm = math.sqrt(sum(value * value for value in right))
        if left_norm == 0 or right_norm == 0:
            return 0.0
        return max(0.0, min(1.0, dot / (left_norm * right_norm)))

    @staticmethod
    def _resolved(
        raw_label: str,
        term: DomainTerm,
        method: AlignmentMethod,
        *,
        confidence: float | None,
        candidate_ids: list[str] | None = None,
    ) -> SemanticMapping:
        return SemanticMapping(
            raw_label=raw_label,
            canonical_id=term.canonical_id,
            method=method,
            confidence=confidence,
            candidate_ids=candidate_ids or [term.canonical_id],
            reason=f"matched by {method.value.lower()}",
        )
