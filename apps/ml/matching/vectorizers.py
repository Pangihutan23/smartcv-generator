"""Word and character TF-IDF with sparse field-aware and unweighted indices."""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import cached_property
from typing import Literal

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from .config import TextVariant
from .representation import BOUNDARY, Record

# Keep common technical punctuation inside a token while ignoring sentence punctuation.
TOKEN = re.compile(r"(?u)(?<!\w)(?:\.[^\W\d_][\w]*|[\w]+)(?:(?:[./-]\w+)|\+\+|#)*")
Analyzer = Literal["word", "char"]


def technical_tokens(text: str) -> list[str]:
    return TOKEN.findall(text)


@dataclass(frozen=True)
class SegmentedWords:
    ngrams: tuple[int, int]

    @cached_property
    def word_analyzer(self):
        return TfidfVectorizer(
            analyzer="word",
            tokenizer=technical_tokens,
            token_pattern=None,
            ngram_range=self.ngrams,
            lowercase=True,
        ).build_analyzer()

    def __call__(self, text: str) -> Iterable[str]:
        for segment in text.split(BOUNDARY):
            yield from self.word_analyzer(segment)


@dataclass(frozen=True)
class TextModel:
    vectorizer: TfidfVectorizer
    analyzer: Analyzer
    variant: TextVariant
    resume_weights: dict[str, float] | None = None
    job_weights: dict[str, float] | None = None

    def transform(self, records: Sequence[Record], kind: str) -> csr_matrix:
        dimensions = (len(records), len(self.vectorizer.vocabulary_))
        if not records:
            return csr_matrix(dimensions, dtype=np.float64)
        weights = self.resume_weights if kind == "resume" else self.job_weights
        if weights is None:
            return self.vectorizer.transform(
                prepare(record.text(), self.analyzer) for record in records
            ).tocsr()
        total = csr_matrix(dimensions, dtype=np.float64)
        for field, weight in weights.items():
            if weight:
                field_matrix = self.vectorizer.transform(
                    prepare(BOUNDARY.join(record.fields[field]), self.analyzer)
                    for record in records
                )
                total += weight * field_matrix
        return normalize(total, norm="l2", copy=False)


def prepare(text: str, analyzer: Analyzer) -> str:
    return text.replace(BOUNDARY, " ") if analyzer == "char" else text


def fit_vectorizer(corpus: Iterable[str], analyzer: Analyzer, variant: TextVariant):
    options = dict(
        lowercase=True,
        min_df=variant.min_df,
        max_df=variant.max_df,
        sublinear_tf=True,
        norm="l2",
        dtype=np.float64,
    )
    if analyzer == "char":
        vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=variant.ngrams, **options)
    else:
        vectorizer = TfidfVectorizer(analyzer=SegmentedWords(variant.ngrams), **options)
    return vectorizer.fit(prepare(text, analyzer) for text in corpus)


def cosine_scores(queries: csr_matrix, candidates: csr_matrix) -> np.ndarray:
    """Cosine for L2 rows. Zero vectors have zero similarity."""
    return (queries @ candidates.T).toarray()


def sparse_bytes(matrix: csr_matrix) -> int:
    return sum(array.nbytes for array in (matrix.data, matrix.indices, matrix.indptr))


@dataclass(frozen=True)
class TextIndex:
    model: TextModel
    resumes: csr_matrix

    @classmethod
    def build(cls, model: TextModel, resumes: list[Record]) -> "TextIndex":
        return cls(model, model.transform(resumes, "resume"))

    def scores(self, jobs: list[Record]) -> np.ndarray:
        return cosine_scores(self.model.transform(jobs, "job"), self.resumes)
