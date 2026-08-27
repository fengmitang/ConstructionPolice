import inspect
import json

import pytest
from pydantic import BaseModel, ValidationError

from construction_police.audit import find_elements
from construction_police.domain import (
    DrawingStage,
    SceneContext,
    SceneElement,
    ToolResult,
)
from construction_police.tools import (
    CanonicalClassInput,
    DuplicateToolError,
    InvalidToolArgumentsError,
    ToolRegistry,
    UnknownToolError,
    build_default_tool_registry,
)
from construction_police.tools import scene as scene_tools


def make_scene(*canonical_classes: str | None) -> SceneContext:
    return SceneContext(
        scene_id="scene-tools",
        drawing_id="drawing-tools",
        stage=DrawingStage.FOUNDATION,
        elements=[
            SceneElement(
                element_id=f"element-{index}",
                raw_label=canonical_class or "未对齐对象",
                canonical_class=canonical_class,
            )
            for index, canonical_class in enumerate(canonical_classes, start=1)
        ],
    )


def test_tool_result_represents_success_and_execution_error() -> None:
    successful = ToolResult(tool="element_exists", success=True, value=False)
    failed = ToolResult(
        tool="element_exists",
        success=False,
        error="upstream scene query failed",
    )

    assert successful.value is False
    assert successful.error is None
    assert failed.value is None
    assert failed.error == "upstream scene query failed"
    assert {"status", "deduction", "rule_result"}.isdisjoint(ToolResult.model_fields)


def test_tool_result_rejects_inconsistent_outcomes() -> None:
    with pytest.raises(ValidationError, match="successful ToolResult"):
        ToolResult(tool="find_elements", success=True, error="unexpected")

    with pytest.raises(ValidationError, match="requires an error"):
        ToolResult(tool="find_elements", success=False)


def test_find_elements_tool_matches_exact_class_and_ignores_interference() -> None:
    registry = build_default_tool_registry()
    scene = make_scene("site_gate", "site_gate_extra", "road", "site_gate", None)

    result = registry.invoke("find_elements", scene, {"canonical_class": "site_gate"})

    assert result.success is True
    assert result.element_ids == ["element-1", "element-4"]
    assert result.raw_values == {
        "canonical_class": "site_gate",
        "matched_count": 2,
    }
    assert result.value == {
        "matched_count": 2,
        "element_ids": ["element-1", "element-4"],
    }
    assert "bbox" not in result.value
    assert "polygon" not in result.value
    assert "attributes" not in result.value


@pytest.mark.parametrize(
    ("classes", "expected_count"),
    [
        (("road",), 0),
        (("site_gate",), 1),
        (("site_gate", "road", "site_gate", "site_gate"), 3),
    ],
)
def test_count_elements_tool_handles_zero_one_and_multiple(
    classes: tuple[str, ...],
    expected_count: int,
) -> None:
    result = build_default_tool_registry().invoke(
        "count_elements",
        make_scene(*classes),
        {"canonical_class": "site_gate"},
    )

    assert result.success is True
    assert result.value == expected_count
    assert result.raw_values["matched_count"] == expected_count


@pytest.mark.parametrize(
    ("classes", "expected"),
    [
        (("tower_crane", "road"), True),
        (("road", None), False),
    ],
)
def test_element_exists_tool_returns_normal_boolean_fact(
    classes: tuple[str | None, ...],
    expected: bool,
) -> None:
    result = build_default_tool_registry().invoke(
        "element_exists",
        make_scene(*classes),
        {"canonical_class": "tower_crane"},
    )

    assert result.success is True
    assert result.value is expected
    assert result.error is None


@pytest.mark.parametrize(
    "tool_name",
    ["find_elements", "count_elements", "element_exists"],
)
def test_valid_canonical_class_without_scene_match_is_normal_result(
    tool_name: str,
) -> None:
    result = build_default_tool_registry().invoke(
        tool_name,
        make_scene("road", None),
        {"canonical_class": "tower_crane"},
    )

    assert result.success is True
    assert result.error is None
    assert result.element_ids == []
    if tool_name == "find_elements":
        assert result.value == {"matched_count": 0, "element_ids": []}
    elif tool_name == "count_elements":
        assert result.value == 0
    else:
        assert result.value is False


@pytest.mark.parametrize(
    "tool_name",
    ["find_elements", "count_elements", "element_exists"],
)
def test_unknown_canonical_class_is_invalid_tool_argument(tool_name: str) -> None:
    with pytest.raises(InvalidToolArgumentsError, match="unknown canonical_class"):
        build_default_tool_registry().invoke(
            tool_name,
            make_scene(),
            {"canonical_class": "invented_canonical_id"},
        )


def test_default_registry_registers_all_scene_tools() -> None:
    registry = build_default_tool_registry()

    assert [spec["name"] for spec in registry.list_specs()] == [
        "find_elements",
        "count_elements",
        "element_exists",
    ]


def test_registry_get_and_list_specs_expose_serializable_tool_contracts() -> None:
    registry = build_default_tool_registry()

    tool = registry.get("find_elements")
    specs = registry.list_specs()

    assert tool.name == "find_elements"
    find_spec = specs[0]
    assert find_spec["description"] == tool.description
    assert find_spec["input_schema"]["type"] == "object"
    assert find_spec["input_schema"]["required"] == ["canonical_class"]
    json.dumps(specs)


def test_registry_rejects_duplicate_registration() -> None:
    registry = build_default_tool_registry()

    with pytest.raises(DuplicateToolError, match="already registered"):
        registry.register(registry.get("find_elements"))


def test_registry_uses_same_unknown_tool_error_for_get_and_invoke() -> None:
    registry = build_default_tool_registry()
    scene = make_scene()

    with pytest.raises(UnknownToolError, match="Unknown Tool"):
        registry.get("unknown")
    with pytest.raises(UnknownToolError, match="Unknown Tool"):
        registry.invoke("unknown", scene, {})


def test_registry_rejects_invalid_arguments_before_tool_execution() -> None:
    registry = build_default_tool_registry()

    with pytest.raises(InvalidToolArgumentsError, match="Invalid arguments"):
        registry.invoke("find_elements", make_scene(), {"canonical_class": "  "})


class RaisingTool:
    name = "raising_tool"
    description = "Raise an execution error for contract testing."
    input_schema = CanonicalClassInput

    def invoke(self, scene: SceneContext, args: BaseModel) -> ToolResult:
        raise RuntimeError("deterministic failure")


class InvalidResultTool:
    name = "invalid_result_tool"
    description = "Return the wrong result type for contract testing."
    input_schema = CanonicalClassInput

    def invoke(self, scene: SceneContext, args: BaseModel) -> ToolResult:
        return {"success": True}  # type: ignore[return-value]


def test_registry_returns_structured_result_for_tool_execution_error() -> None:
    registry = ToolRegistry([RaisingTool()])

    result = registry.invoke(
        "raising_tool",
        make_scene(),
        {"canonical_class": "site_gate"},
    )

    assert result.success is False
    assert result.error == "Tool execution failed: deterministic failure"


def test_registry_returns_diagnostic_error_for_non_tool_result() -> None:
    registry = ToolRegistry([InvalidResultTool()])

    result = registry.invoke(
        "invalid_result_tool",
        make_scene(),
        {"canonical_class": "site_gate"},
    )

    assert result.success is False
    assert result.error == "Tool returned invalid result type: dict"


@pytest.mark.parametrize("tool_name", ["count_elements", "element_exists"])
def test_count_and_exists_scan_scene_once(monkeypatch, tool_name: str) -> None:
    calls = 0

    def recording_find(scene: SceneContext, canonical_class: str):
        nonlocal calls
        calls += 1
        return find_elements(scene, canonical_class)

    monkeypatch.setattr(scene_tools, "find_elements", recording_find)

    build_default_tool_registry().invoke(
        tool_name,
        make_scene("site_gate", "road"),
        {"canonical_class": "site_gate"},
    )

    assert calls == 1


def test_scene_tools_do_not_accept_rule_contract_inputs() -> None:
    for spec in build_default_tool_registry().list_specs():
        assert set(spec["input_schema"]["properties"]) == {"canonical_class"}

    for name in ("find_elements", "count_elements", "element_exists"):
        parameters = inspect.signature(
            build_default_tool_registry().get(name).invoke
        ).parameters
        assert set(parameters) == {"scene", "args"}
