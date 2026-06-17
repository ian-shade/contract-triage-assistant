"""Redline retrieval adapter (RAG over the team's past edits).

Uses TF-IDF + cosine similarity over the redline history. For a redline library
of tens-to-hundreds of entries this is fast, dependency-light, fully offline and
perfectly adequate; embeddings + a vector store (e.g. Chroma) are the documented
scale-up once the corpus grows or fuzzy semantic matching is needed. The
application layer depends only on the :class:`RedlineRetriever` port, so that
swap is a one-line change at the composition root.

Retrieval is filtered by ``field`` first (a redline for 'governing_law' should
never be proposed for 'payment_terms'), then ranked by text similarity.
"""

from __future__ import annotations

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ...domain.models import RedlinePrecedent


class TfidfRedlineRetriever:
    def __init__(self, precedents: list[RedlinePrecedent]) -> None:
        self._precedents = precedents
        self._by_field: dict[str, list[RedlinePrecedent]] = {}
        for p in precedents:
            self._by_field.setdefault(p.field, []).append(p)

        self._vectorisers: dict[str, TfidfVectorizer] = {}
        self._matrices: dict[str, object] = {}
        for field, items in self._by_field.items():
            vec = TfidfVectorizer(stop_words="english")
            self._matrices[field] = vec.fit_transform([p.issue for p in items])
            self._vectorisers[field] = vec

    def retrieve(self, field: str, query: str, k: int = 1) -> list[RedlinePrecedent]:
        items = self._by_field.get(field)
        if not items:
            return []
        if len(items) == 1:
            return items[:k]
        vec = self._vectorisers[field]
        sims = cosine_similarity(vec.transform([query]), self._matrices[field])[0]
        ranked = sorted(range(len(items)), key=lambda i: sims[i], reverse=True)
        return [items[i] for i in ranked[:k]]
