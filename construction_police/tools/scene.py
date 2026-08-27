from pydantic import BaseModel, Field

from construction_police.audit import count_elements, element_exists, find_elements
from construction_police.domain import SceneContext, ToolResult
from construction_police.domain.common import DomainModel, Identifier


class CanonicalClassInput(DomainModel):
    canonical_class: Identifier = Field(
        description="Canonical DomainTerm identifier matched against SceneElement.canonical_class"
    )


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
        return ToolResult(
            tool=self.name,
            success=True,
            value=[element.model_dump(mode="json") for element in matches],
            element_ids=[element.element_id for element in matches],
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
        count = count_elements(scene, canonical_class)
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
        exists = element_exists(scene, canonical_class)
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
