from __future__ import annotations

import math
import re
from collections import Counter

from ..models import StatuteSection

TOKEN_RE = re.compile(r"[a-z0-9]+")

STOPWORDS = frozenset(
    "a an and are as at be by can do does for from how i if in is it me my of on or the to was what when where which who "
    "will with you your shall this that there their they them about tell explain".split()
)


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


class BM25Index:
    def __init__(self, records: list[StatuteSection]) -> None:
        self.records = records
        self.documents = [
            tokenize(
                " ".join(
                    [
                        record.title,
                        record.chapter,
                        record.text_en,
                        record.kind,
                        record.punishment or "",
                        record.trial_court or "",
                    ]
                )
            )
            for record in records
        ]
        self.term_frequency = [Counter(document) for document in self.documents]
        self.document_frequency = Counter(token for document in self.documents for token in set(document))
        self.avg_document_length = sum(map(len, self.documents)) / max(len(self.documents), 1)

    def search(self, query: str, *, limit: int = 5) -> list[tuple[StatuteSection, float]]:
        query_terms = [term for term in tokenize(query) if term not in STOPWORDS]
        if not query_terms:
            return []
        total_documents = len(self.documents)
        scored: list[tuple[StatuteSection, float]] = []
        for index, record in enumerate(self.records):
            document_length = len(self.documents[index])
            score = 0.0
            for term in query_terms:
                frequency = self.term_frequency[index].get(term, 0)
                if not frequency:
                    continue
                df = self.document_frequency.get(term, 0)
                idf = math.log(1 + (total_documents - df + 0.5) / (df + 0.5))
                numerator = frequency * 2.0
                denominator = frequency + 1.5 * (
                    1 - 0.75 + 0.75 * document_length / max(self.avg_document_length, 1)
                )
                score += idf * numerator / denominator
            if score > 0:
                scored.append((record, score))
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:limit]
