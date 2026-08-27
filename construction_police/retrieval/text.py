import re
import unicodedata

from construction_police.domain import Rule, SceneContext
from construction_police.semantics import DomainTermCatalog

_TOKEN_PATTERN = re.compile(r"[a-z0-9_]+|[\u4e00-\u9fff]+")


def tokenize(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", text).lower()
    tokens: list[str] = []
    for part in _TOKEN_PATTERN.findall(normalized):
        if part.isascii():
            tokens.append(part)
            tokens.extend(piece for piece in part.split("_") if piece != part)
            continue
        characters = list(part)
        tokens.extend(characters)
        tokens.extend("".join(characters[index : index + 2]) for index in range(len(part) - 1))
    return tokens


def build_rule_search_text(rule: Rule, term_catalog: DomainTermCatalog) -> str:
    entity_parts: list[str] = []
    for entity in rule.entities:
        term = term_catalog.by_id[entity]
        entity_parts.extend((term.canonical_id, term.canonical_name))
    return f"{rule.text} 实体 {' '.join(entity_parts)}"


def build_scene_query(scene: SceneContext, term_catalog: DomainTermCatalog) -> str:
    canonical_ids = sorted(
        {
            element.canonical_class
            for element in scene.elements
            if element.canonical_class in term_catalog.by_id
        }
    )
    entity_parts: list[str] = []
    for canonical_id in canonical_ids:
        term = term_catalog.by_id[canonical_id]
        entity_parts.extend((term.canonical_id, term.canonical_name))
    entities = " ".join(entity_parts) if entity_parts else "无已对齐场景元素"
    return f"图纸阶段 {scene.stage.value} 场景实体 {entities}"
