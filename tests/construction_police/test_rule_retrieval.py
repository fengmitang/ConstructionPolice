from collections.abc import Sequence
from types import SimpleNamespace

from construction_police.core.config import Settings
from construction_police.domain import (
    DrawingStage,
    Rule,
    RuleMode,
    RuleSet,
    SceneContext,
    SceneElement,
)
from construction_police.retrieval import (
    BM25Retriever,
    HybridRuleRetriever,
    QdrantDenseRetriever,
    RetrievalMethod,
    RuleRetrievalConfig,
    ScoredRule,
    build_rule_search_text,
    build_scene_query,
    reciprocal_rank_fusion,
    tokenize,
)
from construction_police.rules import load_rule_set
from construction_police.semantics import load_domain_terms


class KeywordEmbeddingProvider:
    keywords = ("tower_crane", "site_gate", "construction_road", "site_office")

    def embed(self, texts: Sequence[str]) -> Sequence[Sequence[float]]:
        return [
            [1.0 if keyword in text else 0.0 for keyword in self.keywords]
            for text in texts
        ]


class MockQdrantClient:
    def __init__(self) -> None:
        self.exists = False
        self.vectors_config = None
        self.indexed_fields: list[str] = []
        self.points: dict[str, object] = {}
        self.upsert_calls = 0

    def collection_exists(self, collection_name: str) -> bool:
        return self.exists

    def create_collection(self, **kwargs: object) -> None:
        self.exists = True
        self.vectors_config = kwargs["vectors_config"]

    def get_collection(self, collection_name: str) -> object:
        return SimpleNamespace(
            config=SimpleNamespace(params=SimpleNamespace(vectors=self.vectors_config))
        )

    def create_payload_index(self, **kwargs: object) -> None:
        self.indexed_fields.append(str(kwargs["field_name"]))

    def upsert(self, **kwargs: object) -> None:
        self.upsert_calls += 1
        for point in kwargs["points"]:
            self.points[str(point.id)] = point

    def query_points(self, **kwargs: object) -> object:
        vector_name = str(kwargs["using"])
        query = kwargs["query"]
        allowed = set(kwargs["query_filter"].must[0].match.any)
        scored = []
        for point in self.points.values():
            if point.payload["rule_id"] not in allowed:
                continue
            vector = point.vector[vector_name]
            score = sum(left * right for left, right in zip(query, vector, strict=True))
            scored.append(SimpleNamespace(payload=point.payload, score=score))
        scored.sort(key=lambda point: -point.score)
        return SimpleNamespace(points=scored[: int(kwargs["limit"])])

    def close(self) -> None:
        return None


class StaticRetriever:
    def __init__(self, scores: dict[str, float] | None = None) -> None:
        self.scores = scores or {}
        self.seen_rule_ids: list[str] = []

    def rank(self, query: str, rules: Sequence[Rule], *, limit: int) -> list[ScoredRule]:
        self.seen_rule_ids = [rule.rule_id for rule in rules]
        ranked = [
            ScoredRule(rule_id=rule.rule_id, score=self.scores[rule.rule_id])
            for rule in rules
            if rule.rule_id in self.scores
        ]
        return sorted(ranked, key=lambda item: -item.score)[:limit]


class FailingRetriever:
    def rank(self, query: str, rules: Sequence[Rule], *, limit: int) -> list[ScoredRule]:
        raise RuntimeError("provider offline")


class FailingReranker:
    def rerank(self, query: str, rules: Sequence[Rule]) -> Sequence[float]:
        raise RuntimeError("reranker offline")


class ReverseReranker:
    def rerank(self, query: str, rules: Sequence[Rule]) -> Sequence[float]:
        return [1.0 if rule.rule_id == "second" else 0.1 for rule in rules]


def make_rule(
    rule_id: str,
    text: str,
    entity: str,
    stage: DrawingStage,
    *,
    mandatory: bool = False,
) -> Rule:
    return Rule(
        rule_id=rule_id,
        text=text,
        score=0.2,
        entities=[entity],
        mandatory=mandatory,
        mode=RuleMode.SIMPLE,
        verification_spec={"operator": "exists", "entity": entity},
        source="test",
        version="test",
        applicable_stages=[stage],
    )


def make_scene(
    stage: DrawingStage = DrawingStage.FOUNDATION,
    *canonical_classes: str,
) -> SceneContext:
    return SceneContext(
        scene_id="scene-1",
        drawing_id="drawing-1",
        stage=stage,
        elements=[
            SceneElement(
                element_id=f"E{index}",
                raw_label="原始标签不进入查询",
                canonical_class=canonical_class,
            )
            for index, canonical_class in enumerate(canonical_classes, start=1)
        ],
    )


def make_service(
    rules: list[Rule],
    dense,
    *,
    sparse=None,
    reranker=None,
    config: RuleRetrievalConfig | None = None,
) -> HybridRuleRetriever:
    return HybridRuleRetriever(
        RuleSet(rule_set_id="test-rules", name="test", version="test", rules=rules),
        load_domain_terms(),
        dense,
        sparse_retriever=sparse,
        reranker=reranker,
        config=config,
    )


def test_query_uses_stage_and_canonical_terms_without_raw_cv_payload() -> None:
    query = build_scene_query(
        make_scene(DrawingStage.FOUNDATION, "tower_crane"),
        load_domain_terms(),
    )

    assert "FOUNDATION" in query
    assert "tower_crane" in query
    assert "塔吊" in query
    assert "原始标签不进入查询" not in query


def test_chinese_tokenizer_is_stable_and_keeps_canonical_ids() -> None:
    tokens = tokenize("塔吊覆盖钢筋加工场 tower_crane")

    assert "塔吊" in tokens
    assert "钢筋" in tokens
    assert "tower_crane" in tokens
    assert "tower" in tokens


def test_dense_retrieval_ranks_semantically_matching_rule_first() -> None:
    catalog = load_domain_terms()
    rules = [
        make_rule("tower", "应包含塔吊", "tower_crane", DrawingStage.FOUNDATION),
        make_rule("gate", "应包含大门", "site_gate", DrawingStage.FOUNDATION),
    ]
    client = MockQdrantClient()
    retriever = QdrantDenseRetriever(
        KeywordEmbeddingProvider(),
        catalog,
        rules,
        Settings(_env_file=None, qdrant_dense_vector_size=4),
        client=client,
    )

    ranked = retriever.rank("场景实体 tower_crane 塔吊", rules, limit=2)

    assert [item.rule_id for item in ranked] == ["tower", "gate"]
    assert ranked[0].score == 1.0
    assert set(client.indexed_fields) == {"rule_id", "applicable_stages"}
    assert {point.payload["rule_id"] for point in client.points.values()} == {"tower", "gate"}
    assert all(
        point.payload["applicable_stages"] == ["FOUNDATION"]
        for point in client.points.values()
    )


def test_qdrant_rule_upsert_is_repeatable_without_duplicate_points() -> None:
    catalog = load_domain_terms()
    rules = [make_rule("tower", "应包含塔吊", "tower_crane", DrawingStage.FOUNDATION)]
    client = MockQdrantClient()
    retriever = QdrantDenseRetriever(
        KeywordEmbeddingProvider(),
        catalog,
        rules,
        Settings(_env_file=None, qdrant_dense_vector_size=4),
        client=client,
    )

    retriever.initialize()
    point_ids = set(client.points)
    retriever.initialize(force=True)

    assert set(client.points) == point_ids
    assert len(client.points) == 1
    assert client.upsert_calls == 2


def test_bm25_retrieval_supports_chinese_rule_text() -> None:
    catalog = load_domain_terms()
    rules = [
        make_rule("tower", "塔吊应覆盖钢筋加工场", "tower_crane", DrawingStage.FOUNDATION),
        make_rule("gate", "施工阶段应设置大门", "site_gate", DrawingStage.FOUNDATION),
    ]
    retriever = BM25Retriever(lambda rule: build_rule_search_text(rule, catalog))

    ranked = retriever.rank("塔吊覆盖钢筋加工场", rules, limit=2)

    assert ranked[0].rule_id == "tower"
    assert ranked[0].score > ranked[1].score


def test_rrf_preserves_source_ranks_and_scores() -> None:
    fused = reciprocal_rank_fusion(
        [ScoredRule(rule_id="a", score=0.9), ScoredRule(rule_id="b", score=0.8)],
        [ScoredRule(rule_id="b", score=4.0), ScoredRule(rule_id="c", score=3.0)],
        k=60,
    )

    assert [item.rule_id for item in fused] == ["b", "a", "c"]
    assert fused[0].dense_rank == 2
    assert fused[0].dense_score == 0.8
    assert fused[0].sparse_rank == 1
    assert fused[0].sparse_score == 4.0
    assert fused[0].rrf_score == 1 / 62 + 1 / 61


def test_stage_filtering_happens_before_retrieval_and_injection() -> None:
    foundation = make_rule(
        "foundation", "基础规则", "tower_crane", DrawingStage.FOUNDATION
    )
    decoration = make_rule(
        "decoration",
        "装饰规则",
        "site_gate",
        DrawingStage.DECORATION,
        mandatory=True,
    )
    dense = StaticRetriever({"foundation": 1.0, "decoration": 2.0})
    result = make_service([foundation, decoration], dense, sparse=StaticRetriever()).retrieve(
        make_scene(DrawingStage.FOUNDATION, "tower_crane")
    )

    assert dense.seen_rule_ids == ["foundation"]
    assert [item.rule.rule_id for item in result.rules] == ["foundation"]


def test_dense_failure_still_returns_bm25_results() -> None:
    gate = make_rule("gate", "施工阶段应设置大门", "site_gate", DrawingStage.FOUNDATION)
    catalog = load_domain_terms()
    sparse = BM25Retriever(lambda rule: build_rule_search_text(rule, catalog))

    result = make_service([gate], FailingRetriever(), sparse=sparse).retrieve(
        make_scene(DrawingStage.FOUNDATION, "site_gate")
    )

    assert [item.rule.rule_id for item in result.rules] == ["gate"]
    assert result.rules[0].methods == [RetrievalMethod.BM25]
    assert "provider offline" in result.dense_error


def test_empty_bm25_results_do_not_hide_dense_results() -> None:
    tower = make_rule("tower", "应包含塔吊", "tower_crane", DrawingStage.FOUNDATION)

    result = make_service(
        [tower],
        StaticRetriever({"tower": 0.9}),
        sparse=StaticRetriever(),
    ).retrieve(make_scene(DrawingStage.FOUNDATION, "tower_crane"))

    assert [item.rule.rule_id for item in result.rules] == ["tower"]
    assert result.rules[0].methods == [RetrievalMethod.DENSE]
    assert result.sparse_error is None


def test_reranker_failure_falls_back_to_rrf_order() -> None:
    first = make_rule("first", "塔吊规则", "tower_crane", DrawingStage.FOUNDATION)
    second = make_rule("second", "大门规则", "site_gate", DrawingStage.FOUNDATION)
    result = make_service(
        [first, second],
        StaticRetriever({"first": 1.0, "second": 0.5}),
        sparse=StaticRetriever(),
        reranker=FailingReranker(),
    ).retrieve(make_scene(DrawingStage.FOUNDATION, "tower_crane"))

    assert [item.rule.rule_id for item in result.rules] == ["first", "second"]
    assert all(item.rerank_score is None for item in result.rules)
    assert "reranker offline" in result.rerank_error


def test_reranker_reorders_rrf_candidates_and_preserves_scores() -> None:
    first = make_rule("first", "塔吊规则", "tower_crane", DrawingStage.FOUNDATION)
    second = make_rule("second", "大门规则", "site_gate", DrawingStage.FOUNDATION)
    result = make_service(
        [first, second],
        StaticRetriever({"first": 1.0, "second": 0.5}),
        sparse=StaticRetriever(),
        reranker=ReverseReranker(),
    ).retrieve(make_scene(DrawingStage.FOUNDATION, "tower_crane"))

    assert [item.rule.rule_id for item in result.rules] == ["second", "first"]
    assert [item.rerank_score for item in result.rules] == [1.0, 0.1]
    assert result.rerank_error is None


def test_mandatory_rule_is_injected_once_when_not_recalled() -> None:
    recalled = make_rule("recalled", "塔吊规则", "tower_crane", DrawingStage.FOUNDATION)
    mandatory = make_rule(
        "mandatory",
        "大门规则",
        "site_gate",
        DrawingStage.FOUNDATION,
        mandatory=True,
    )
    result = make_service(
        [recalled, mandatory],
        StaticRetriever({"recalled": 1.0}),
        sparse=StaticRetriever(),
        config=RuleRetrievalConfig(final_top_k=1),
    ).retrieve(make_scene(DrawingStage.FOUNDATION, "tower_crane"))

    assert [item.rule.rule_id for item in result.rules] == ["recalled", "mandatory"]
    assert result.rules[1].mandatory_injected is True
    assert result.rules[1].methods == [RetrievalMethod.MANDATORY]


def test_recalled_mandatory_rule_is_not_duplicated_or_marked_injected() -> None:
    mandatory = make_rule(
        "mandatory",
        "大门规则",
        "site_gate",
        DrawingStage.FOUNDATION,
        mandatory=True,
    )
    result = make_service(
        [mandatory],
        StaticRetriever({"mandatory": 1.0}),
        sparse=StaticRetriever(),
    ).retrieve(make_scene(DrawingStage.FOUNDATION, "site_gate"))

    assert len(result.rules) == 1
    assert result.rules[0].mandatory_injected is False
    assert result.rules[0].methods == [RetrievalMethod.DENSE]


def test_mvp_retrieval_restores_rules_and_injects_all_applicable_mandatory_rules() -> None:
    rule_set = load_rule_set()
    service = HybridRuleRetriever(
        rule_set,
        load_domain_terms(),
        StaticRetriever({"foundation_tower_crane_exists": 1.0}),
        sparse_retriever=StaticRetriever(),
        config=RuleRetrievalConfig(final_top_k=1),
    )

    result = service.retrieve(make_scene(DrawingStage.FOUNDATION, "tower_crane"))

    expected = {
        rule.rule_id
        for rule in rule_set.rules
        if DrawingStage.FOUNDATION in rule.applicable_stages
    }
    assert {item.rule.rule_id for item in result.rules} == expected
    assert len(result.rules) == len(expected)
    assert all(item.rule in rule_set.rules for item in result.rules)
