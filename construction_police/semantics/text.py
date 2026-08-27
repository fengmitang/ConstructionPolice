import re
import unicodedata

from construction_police.domain import DomainTerm


def normalize_term(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).strip().casefold()
    return re.sub(r"\s+", "", normalized)


def build_term_search_text(term: DomainTerm) -> str:
    aliases = "、".join(term.aliases) or "无"
    cv_labels = "、".join(term.cv_labels) or "无"
    return (
        f"标准概念：{term.canonical_name}；标准ID：{term.canonical_id}；"
        f"别名：{aliases}；CV标签：{cv_labels}"
    )
