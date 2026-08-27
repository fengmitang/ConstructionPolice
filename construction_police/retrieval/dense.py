from collections.abc import Sequence
from typing import Protocol
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models

from construction_police.core.config import Settings
from construction_police.domain import Rule
from construction_police.retrieval.models import ScoredRule
from construction_police.retrieval.text import build_rule_search_text
from construction_police.semantics import DomainTermCatalog


class EmbeddingProvider(Protocol):
    def embed(self, texts: Sequence[str]) -> Sequence[Sequence[float]]: ...


class DenseRetriever(Protocol):
    def rank(self, query: str, rules: Sequence[Rule], *, limit: int) -> list[ScoredRule]: ...


class QdrantClientProtocol(Protocol):
    def collection_exists(self, collection_name: str) -> bool: ...

    def create_collection(self, **kwargs: object) -> object: ...

    def get_collection(self, collection_name: str) -> object: ...

    def create_payload_index(self, **kwargs: object) -> object: ...

    def upsert(self, **kwargs: object) -> object: ...

    def query_points(self, **kwargs: object) -> object: ...

    def close(self) -> None: ...


class QdrantRuleCollectionError(RuntimeError):
    """Raised when the existing Rule collection is incompatible with configuration."""


class QdrantDenseRetriever:
    PAYLOAD_INDEXES = ("rule_id", "applicable_stages")

    def __init__(
        self,
        provider: EmbeddingProvider,
        term_catalog: DomainTermCatalog,
        rules: Sequence[Rule],
        settings: Settings,
        *,
        client: QdrantClientProtocol | None = None,
    ) -> None:
        self._provider = provider
        self._term_catalog = term_catalog
        self._rules = tuple(rules)
        self._settings = settings
        self._owns_client = client is None
        self._client = client or QdrantClient(
            url=str(settings.qdrant_url),
            timeout=settings.qdrant_timeout,
        )
        self._initialized = False

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def initialize(self, *, force: bool = False) -> None:
        if self._initialized and not force:
            return
        self._ensure_collection()
        self._upsert_rules()
        self._initialized = True

    def rank(self, query: str, rules: Sequence[Rule], *, limit: int) -> list[ScoredRule]:
        if not query.strip() or limit <= 0 or not rules:
            return []
        self.initialize()
        query_vector = self._embed([query])[0]
        allowed_rule_ids = [rule.rule_id for rule in rules]
        response = self._client.query_points(
            collection_name=self._settings.qdrant_rule_collection,
            query=query_vector,
            using=self._settings.qdrant_dense_vector_name,
            query_filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="rule_id",
                        match=models.MatchAny(any=allowed_rule_ids),
                    )
                ]
            ),
            limit=limit,
            with_payload=True,
            with_vectors=False,
        )
        allowed = set(allowed_rule_ids)
        ranked: list[ScoredRule] = []
        for point in response.points:
            payload = point.payload or {}
            rule_id = payload.get("rule_id")
            if not isinstance(rule_id, str) or rule_id not in allowed:
                raise ValueError("Qdrant Rule point has an invalid rule_id payload")
            ranked.append(ScoredRule(rule_id=rule_id, score=float(point.score)))
        return ranked

    def _ensure_collection(self) -> None:
        name = self._settings.qdrant_rule_collection
        if not self._client.collection_exists(name):
            self._client.create_collection(
                collection_name=name,
                vectors_config={
                    self._settings.qdrant_dense_vector_name: models.VectorParams(
                        size=self._settings.qdrant_dense_vector_size,
                        distance=models.Distance.COSINE,
                    )
                },
            )
        else:
            self._validate_collection()
        for field_name in self.PAYLOAD_INDEXES:
            self._client.create_payload_index(
                collection_name=name,
                field_name=field_name,
                field_schema=models.PayloadSchemaType.KEYWORD,
                wait=True,
            )

    def _validate_collection(self) -> None:
        info = self._client.get_collection(self._settings.qdrant_rule_collection)
        vectors = info.config.params.vectors
        vector = (
            vectors.get(self._settings.qdrant_dense_vector_name)
            if isinstance(vectors, dict)
            else None
        )
        if vector is None or vector.size != self._settings.qdrant_dense_vector_size:
            raise QdrantRuleCollectionError(
                "existing Rule collection vector name or size does not match configuration"
            )
        if vector.distance != models.Distance.COSINE:
            raise QdrantRuleCollectionError("existing Rule collection must use cosine distance")

    def _upsert_rules(self) -> None:
        texts = [build_rule_search_text(rule, self._term_catalog) for rule in self._rules]
        vectors = self._embed(texts)
        points = [
            models.PointStruct(
                id=str(uuid5(NAMESPACE_URL, f"construction-police-rule:{rule.rule_id}")),
                vector={self._settings.qdrant_dense_vector_name: vector},
                payload={
                    "rule_id": rule.rule_id,
                    "applicable_stages": [stage.value for stage in rule.applicable_stages],
                    "source": rule.source,
                    "version": rule.version,
                },
            )
            for rule, vector in zip(self._rules, vectors, strict=True)
        ]
        batch_size = self._settings.qdrant_upsert_batch_size
        for offset in range(0, len(points), batch_size):
            self._client.upsert(
                collection_name=self._settings.qdrant_rule_collection,
                points=points[offset : offset + batch_size],
                wait=True,
            )

    def _embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors = [[float(value) for value in vector] for vector in self._provider.embed(texts)]
        if len(vectors) != len(texts):
            raise ValueError("embedding provider returned an unexpected vector count")
        if any(len(vector) != self._settings.qdrant_dense_vector_size for vector in vectors):
            raise ValueError("embedding vector size does not match Qdrant configuration")
        return vectors
