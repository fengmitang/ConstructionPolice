import asyncio

import pytest
from pydantic import ValidationError

from construction_police.core.config import Settings
from construction_police.domain import (
    AlignmentMethod,
    DrawingStage,
    SceneCapabilities,
    SceneContext,
    SceneElement,
    SemanticMapping,
)
from construction_police.semantics import SemanticAligner, load_domain_terms


def align(aligner: SemanticAligner, raw_label: str) -> SemanticMapping:
    return asyncio.run(aligner.align(raw_label))


def test_domain_term_catalog_contains_mvp_terms() -> None:
    catalog = load_domain_terms()

    assert len(catalog.terms) == 20
    assert {
        "tower_crane",
        "site_gate",
        "construction_road",
        "rebar_processing_yard",
        "site_office",
        "toilet",
        "site_boundary",
        "prefabricated_yard",
        "main_building",
        "wheel_wash",
        "vertical_transport_equipment",
    } <= catalog.by_id.keys()

    configured = SemanticAligner.from_settings(
        catalog,
        settings=Settings(_env_file=None, alignment_threshold=0.91),
    )
    assert configured.embedding_threshold == 0.91


def test_exact_alias_and_cv_label_matching() -> None:
    aligner = SemanticAligner(load_domain_terms())

    exact = align(aligner, " 塔吊 ")
    alias = align(aligner, "出入口")
    cv_label = align(aligner, "红线")

    assert (exact.canonical_id, exact.method) == ("tower_crane", AlignmentMethod.EXACT)
    assert (alias.canonical_id, alias.method) == ("site_gate", AlignmentMethod.ALIAS)
    assert (cv_label.canonical_id, cv_label.method) == (
        "site_boundary",
        AlignmentMethod.CV_LABEL,
    )


def test_embedding_candidate_matching_with_test_double() -> None:
    class FakeEmbeddingProvider:
        def encode_dense(self, texts: list[str], **_) -> list[list[float]]:
            vectors = []
            for text in texts:
                if text == "垂直运送装置" or "标准ID：vertical_transport_equipment" in text:
                    vectors.append([1.0, 0.0])
                else:
                    vectors.append([0.0, 1.0])
            return vectors

    aligner = SemanticAligner(
        load_domain_terms(),
        embedding_provider=FakeEmbeddingProvider(),
        embedding_threshold=0.9,
    )

    mapping = align(aligner, "垂直运送装置")

    assert mapping.method is AlignmentMethod.EMBEDDING
    assert mapping.canonical_id == "vertical_transport_equipment"
    assert mapping.confidence == pytest.approx(1.0)


def test_llm_fallback_is_limited_to_catalog_candidates() -> None:
    class ValidSelector:
        async def select_term(self, raw_label, candidates):
            assert raw_label == "工地门口设施"
            assert all(candidate.canonical_id for candidate in candidates)
            return "site_gate"

    valid = align(
        SemanticAligner(load_domain_terms(), llm_selector=ValidSelector()),
        "工地门口设施",
    )
    assert (valid.canonical_id, valid.method) == ("site_gate", AlignmentMethod.LLM)

    class InventingSelector:
        async def select_term(self, raw_label, candidates):
            return "invented_taxonomy"

    rejected = align(
        SemanticAligner(load_domain_terms(), llm_selector=InventingSelector()),
        "未知设施",
    )
    assert rejected.method is AlignmentMethod.UNRESOLVED
    assert rejected.canonical_id is None
    assert "out_of_taxonomy" in rejected.reason


def test_external_services_unavailable_preserves_basic_flow() -> None:
    class OfflineEmbedding:
        def encode_dense(self, texts, **_):
            raise ConnectionError("embedding offline")

    class OfflineLLM:
        async def select_term(self, raw_label, candidates):
            raise ConnectionError("llm offline")

    aligner = SemanticAligner(
        load_domain_terms(),
        embedding_provider=OfflineEmbedding(),
        llm_selector=OfflineLLM(),
    )

    assert align(aligner, "场地大门").canonical_id == "site_gate"
    unresolved = align(aligner, "完全未知对象")
    assert unresolved.method is AlignmentMethod.UNRESOLVED
    assert unresolved.canonical_id is None
    assert "embedding:ConnectionError" in unresolved.reason
    assert "llm:ConnectionError" in unresolved.reason


def test_align_scene_writes_canonical_ids_and_preserves_raw_labels() -> None:
    scene = SceneContext(
        scene_id="scene-1",
        drawing_id="drawing-1",
        stage=DrawingStage.FOUNDATION,
        elements=[
            SceneElement(element_id="E0001", raw_label="大门"),
            SceneElement(element_id="E0002", raw_label="未知图元"),
        ],
        capabilities=SceneCapabilities(),
    )

    aligned_scene, mappings = asyncio.run(
        SemanticAligner(load_domain_terms()).align_scene(scene)
    )

    assert [element.raw_label for element in aligned_scene.elements] == ["大门", "未知图元"]
    assert [element.canonical_class for element in aligned_scene.elements] == [
        "site_gate",
        None,
    ]
    assert [mapping.method for mapping in mappings] == [
        AlignmentMethod.CV_LABEL,
        AlignmentMethod.UNRESOLVED,
    ]


def test_semantic_mapping_serialization_and_constraints() -> None:
    mapping = SemanticMapping(
        raw_label="红线",
        canonical_id="site_boundary",
        method=AlignmentMethod.CV_LABEL,
        confidence=1.0,
        candidate_ids=["site_boundary"],
        reason="matched by cv_label",
    )
    assert SemanticMapping.model_validate_json(mapping.model_dump_json()) == mapping

    with pytest.raises(ValidationError, match="unique"):
        SemanticMapping(
            raw_label="红线",
            canonical_id="site_boundary",
            method=AlignmentMethod.CV_LABEL,
            candidate_ids=["site_boundary", "site_boundary"],
        )
