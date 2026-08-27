from pathlib import Path

import yaml

from construction_police.domain import RuleSet
from construction_police.semantics import DomainTermCatalog, load_domain_terms

DEFAULT_RULE_SET_PATH = Path(__file__).resolve().parents[2] / "data" / "rules" / "mvp_rules.yaml"


def load_rule_set(
    path: Path | None = None,
    term_catalog: DomainTermCatalog | None = None,
) -> RuleSet:
    resolved_path = path or DEFAULT_RULE_SET_PATH
    payload = yaml.safe_load(resolved_path.read_text(encoding="utf-8"))
    rule_set = RuleSet.model_validate(payload)
    catalog = term_catalog or load_domain_terms()

    unknown_entities = sorted(
        {
            entity
            for rule in rule_set.rules
            for entity in rule.entities
            if entity not in catalog.by_id
        }
    )
    if unknown_entities:
        joined = ", ".join(unknown_entities)
        raise ValueError(f"rule entities missing from DomainTerm catalog: {joined}")

    return rule_set
