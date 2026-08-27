import math
from collections import Counter
from collections.abc import Callable, Sequence

from construction_police.domain import Rule
from construction_police.retrieval.models import ScoredRule
from construction_police.retrieval.text import tokenize


class BM25Retriever:
    def __init__(
        self,
        document_builder: Callable[[Rule], str],
        *,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        if k1 <= 0 or not 0 <= b <= 1:
            raise ValueError("BM25 requires k1 > 0 and 0 <= b <= 1")
        self._document_builder = document_builder
        self._k1 = k1
        self._b = b

    def rank(self, query: str, rules: Sequence[Rule], *, limit: int) -> list[ScoredRule]:
        query_terms = tokenize(query)
        if not query_terms or limit <= 0 or not rules:
            return []

        documents = [tokenize(self._document_builder(rule)) for rule in rules]
        average_length = sum(map(len, documents)) / len(documents)
        if average_length == 0:
            return []
        document_frequency = Counter(
            term for document in documents for term in set(document)
        )
        query_frequency = Counter(query_terms)
        scored: list[ScoredRule] = []
        for rule, document in zip(rules, documents, strict=True):
            frequencies = Counter(document)
            score = sum(
                self._term_score(
                    frequency=frequencies.get(term, 0),
                    document_length=len(document),
                    average_length=average_length,
                    document_frequency=document_frequency[term],
                    document_count=len(documents),
                )
                * query_count
                for term, query_count in query_frequency.items()
            )
            if score > 0:
                scored.append(ScoredRule(rule_id=rule.rule_id, score=score))
        return sorted(scored, key=lambda item: (-item.score, item.rule_id))[:limit]

    def _term_score(
        self,
        *,
        frequency: int,
        document_length: int,
        average_length: float,
        document_frequency: int,
        document_count: int,
    ) -> float:
        if frequency == 0:
            return 0.0
        inverse_document_frequency = math.log(
            1 + (document_count - document_frequency + 0.5) / (document_frequency + 0.5)
        )
        normalization = frequency + self._k1 * (
            1 - self._b + self._b * document_length / average_length
        )
        return inverse_document_frequency * frequency * (self._k1 + 1) / normalization
