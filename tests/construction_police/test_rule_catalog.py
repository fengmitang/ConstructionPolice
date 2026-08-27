from hashlib import sha256
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from construction_police.domain import DrawingStage, RuleMode, RuleSet
from construction_police.rules import DEFAULT_RULE_SET_PATH, load_rule_set

SOURCE_PATH = Path(__file__).resolve().parents[2] / "knowledge" / "source" / "rules.txt"
ALL_STAGES = set(DrawingStage)
FOUNDATION_RULE_IDS = {
    "foundation_tower_crane_exists",
    "foundation_tower_crane_covers_main_building",
    "foundation_tower_crane_covers_rebar_yard",
    "foundation_tower_crane_covers_prefabricated_yard",
    "foundation_site_boundary_exists",
    "foundation_construction_road_exists",
    "foundation_site_gate_exists",
    "foundation_site_gate_connects_main_road",
}
COMMON_RULE_IDS = {
    "common_site_gate_minimum_one",
    "common_road_exists",
    "common_site_office_exists",
    "common_office_avoids_fall_and_crane_radius",
}


def test_mvp_rule_file_loads_as_valid_rule_set() -> None:
    rule_set = load_rule_set()

    assert isinstance(rule_set, RuleSet)
    assert rule_set.rule_set_id == "construction_layout_mvp"
    assert len(rule_set.rules) == 12
    assert len({rule.rule_id for rule in rule_set.rules}) == 12


def test_scores_and_stages_match_atomic_source_items() -> None:
    rules = {rule.rule_id: rule for rule in load_rule_set().rules}

    assert {rule.score for rule in rules.values()} == {0.2}
    for rule_id in FOUNDATION_RULE_IDS:
        assert set(rules[rule_id].applicable_stages) == {DrawingStage.FOUNDATION}
    for rule_id in COMMON_RULE_IDS:
        assert set(rules[rule_id].applicable_stages) == ALL_STAGES


def test_rules_trace_to_current_source_snapshot() -> None:
    source_version = f"sha256:{sha256(SOURCE_PATH.read_bytes()).hexdigest()}"

    for rule in load_rule_set().rules:
        assert rule.document_id == "construction_layout_review_principles"
        assert rule.source.startswith("knowledge/source/rules.txt#")
        assert rule.version == source_version


def test_entities_resolve_and_verification_specs_use_supported_shape() -> None:
    rule_set = load_rule_set()
    simple_rules = [rule for rule in rule_set.rules if rule.mode is RuleMode.SIMPLE]
    complex_rules = [rule for rule in rule_set.rules if rule.mode is RuleMode.COMPLEX]

    assert len(simple_rules) == 7
    assert len(complex_rules) == 5
    assert {rule.verification_spec.operator for rule in simple_rules} == {"exists", "count"}
    assert all(rule.verification_spec.entity in rule.entities for rule in simple_rules)
    assert all(rule.verification_spec is None for rule in complex_rules)


def test_loader_rejects_entity_missing_from_domain_term_catalog(tmp_path: Path) -> None:
    payload = yaml.safe_load(DEFAULT_RULE_SET_PATH.read_text(encoding="utf-8"))
    payload["rules"][0]["entities"] = ["invented_entity"]
    payload["rules"][0]["verification_spec"]["entity"] = "invented_entity"
    rule_path = tmp_path / "invalid_rules.yaml"
    rule_path.write_text(yaml.safe_dump(payload, allow_unicode=True), encoding="utf-8")

    with pytest.raises(ValueError, match="invented_entity"):
        load_rule_set(rule_path)


@pytest.mark.parametrize(
    ("verification_spec", "message"),
    [
        ({"operator": "count", "entity": "site_gate"}, "requires minimum"),
        ({"operator": "exists", "entity": "site_gate", "minimum": 1}, "must not define"),
        ({"operator": "contains", "entity": "site_gate"}, "verification_spec.operator"),
    ],
)
def test_rule_schema_rejects_invalid_verification_specs(
    verification_spec: dict[str, object],
    message: str,
) -> None:
    payload = yaml.safe_load(DEFAULT_RULE_SET_PATH.read_text(encoding="utf-8"))
    payload["rules"][0]["verification_spec"] = verification_spec

    with pytest.raises(ValidationError, match=message):
        RuleSet.model_validate(payload)
