from functools import lru_cache

from pydantic import BaseModel, Field, field_validator

from construction_police.audit import find_elements
from construction_police.domain import SceneContext, ToolResult
from construction_police.domain.common import DomainModel, Identifier
from construction_police.semantics import DomainTermCatalog, load_domain_terms


@lru_cache(maxsize=1)
def _domain_term_catalog() -> DomainTermCatalog:
    return load_domain_terms()


class CanonicalClassInput(DomainModel):
    canonical_class: Identifier = Field(
        description="Canonical DomainTerm identifier matched against SceneElement.canonical_class"
    )

    @field_validator("canonical_class")
    @classmethod
    def validate_known_canonical_class(cls, value: str) -> str:
        if value not in _domain_term_catalog().by_id:
            raise ValueError(f"unknown canonical_class: {value}")
        return value


def _validated_args(args: BaseModel) -> CanonicalClassInput:
    if not isinstance(args, CanonicalClassInput):
        raise TypeError("scene Tool requires CanonicalClassInput")
    return args


class FindElementsTool:
    name = "find_elements"
    description = "Find scene elements whose canonical_class exactly matches the requested class."
    input_schema = CanonicalClassInput

    def invoke(self, scene: SceneContext, args: BaseModel) -> ToolResult:
        canonical_class = _validated_args(args).canonical_class
        matches = find_elements(scene, canonical_class)
        element_ids = [element.element_id for element in matches]
        return ToolResult(
            tool=self.name,
            success=True,
            value={
                "matched_count": len(matches),
                "element_ids": element_ids,
            },
            element_ids=element_ids,
            raw_values={
                "canonical_class": canonical_class,
                "matched_count": len(matches),
            },
        )


class CountElementsTool:
    name = "count_elements"
    description = "Count scene elements whose canonical_class exactly matches the requested class."
    input_schema = CanonicalClassInput

    def invoke(self, scene: SceneContext, args: BaseModel) -> ToolResult:
        canonical_class = _validated_args(args).canonical_class
        matches = find_elements(scene, canonical_class)
        count = len(matches)
        return ToolResult(
            tool=self.name,
            success=True,
            value=count,
            element_ids=[element.element_id for element in matches],
            raw_values={"canonical_class": canonical_class, "matched_count": count},
        )


class ElementExistsTool:
    name = "element_exists"
    description = "Check whether any scene element exactly matches the requested canonical_class."
    input_schema = CanonicalClassInput

    def invoke(self, scene: SceneContext, args: BaseModel) -> ToolResult:
        canonical_class = _validated_args(args).canonical_class
        matches = find_elements(scene, canonical_class)
        exists = bool(matches)
        return ToolResult(
            tool=self.name,
            success=True,
            value=exists,
            element_ids=[element.element_id for element in matches],
            raw_values={
                "canonical_class": canonical_class,
                "matched_count": len(matches),
            },
        )
