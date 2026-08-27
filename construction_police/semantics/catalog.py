from pathlib import Path

import yaml
from pydantic import Field, model_validator

from construction_police.domain import DomainTerm
from construction_police.domain.common import DomainModel, NonEmptyText
from construction_police.semantics.text import normalize_term

DEFAULT_TERMS_PATH = Path(__file__).resolve().parents[2] / "data" / "terms" / "domain_terms.yaml"


class DomainTermFile(DomainModel):
    version: NonEmptyText
    terms: list[DomainTerm] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_ids(self) -> "DomainTermFile":
        ids = [term.canonical_id for term in self.terms]
        if len(ids) != len(set(ids)):
            raise ValueError("canonical ids must be unique")
        return self


class DomainTermCatalog:
    def __init__(self, term_file: DomainTermFile) -> None:
        self.version = term_file.version
        self.terms = tuple(term_file.terms)
        self.by_id = {term.canonical_id: term for term in self.terms}
        self._canonical = self._build_index(
            (expression, term)
            for term in self.terms
            for expression in (term.canonical_id, term.canonical_name)
        )
        self._cv_labels = self._build_index(
            (label, term) for term in self.terms for label in term.cv_labels
        )
        self._aliases = self._build_index(
            (alias, term) for term in self.terms for alias in term.aliases
        )
        self._validate_expression_ownership()

    def canonical_match(self, value: str) -> DomainTerm | None:
        return self._canonical.get(normalize_term(value))

    def cv_label_match(self, value: str) -> DomainTerm | None:
        return self._cv_labels.get(normalize_term(value))

    def alias_match(self, value: str) -> DomainTerm | None:
        return self._aliases.get(normalize_term(value))

    @staticmethod
    def _build_index(entries) -> dict[str, DomainTerm]:
        index: dict[str, DomainTerm] = {}
        for expression, term in entries:
            key = normalize_term(expression)
            existing = index.get(key)
            if existing is not None and existing.canonical_id != term.canonical_id:
                raise ValueError(
                    f"term expression {expression!r} maps to multiple canonical ids"
                )
            index[key] = term
        return index

    def _validate_expression_ownership(self) -> None:
        owners: dict[str, str] = {}
        for index in (self._canonical, self._cv_labels, self._aliases):
            for expression, term in index.items():
                existing = owners.get(expression)
                if existing is not None and existing != term.canonical_id:
                    raise ValueError(
                        f"normalized expression {expression!r} maps to multiple canonical ids"
                    )
                owners[expression] = term.canonical_id


def load_domain_terms(path: Path | None = None) -> DomainTermCatalog:
    resolved_path = path or DEFAULT_TERMS_PATH
    payload = yaml.safe_load(resolved_path.read_text(encoding="utf-8"))
    return DomainTermCatalog(DomainTermFile.model_validate(payload))
