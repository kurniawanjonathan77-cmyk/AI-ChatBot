"""tfidf.py — Implementasi TF-IDF + Cosine Similarity buatan sendiri (deterministik)."""

from __future__ import annotations

from collections import Counter
import math
from typing import Iterable

from sklearn.feature_extraction.text import TfidfVectorizer as SKL_TfidfVectorizer


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Hitung cosine similarity antara dua vektor list berdimensi sama."""
    if len(a) != len(b):
        raise ValueError("Vektor ukuran tidak cocok.")
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return sum(x * y for x, y in zip(a, b)) / (norm_a * norm_b)


class TfidfBuatan:
    """Implementasi TF-IDF (sublinear TF + smooth IDF + L2 norm) dari nol."""

    def __init__(self) -> None:
        self.vocab: list[str] = []
        self.vocab_index: dict[str, int] = {}
        self.N: int = 0
        self.idf: dict[str, float] = {}
        self.oov_idf: float = 1.0
        self.doc_vectors: list[list[float]] = []

    def fit(self, corpus: list[str]) -> "TfidfBuatan":
        """Bangun vocabulary terurut alfabetis, nilai IDF, dan vektor dokumen."""
        vocab_set: set[str] = set()
        df: Counter[str] = Counter()
        for dokumen in corpus:
            tokens = dokumen.split()
            vocab_set.update(tokens)
            for token in set(tokens):
                df[token] += 1

        # Urutkan alfabetis agar deterministik dan cocok dengan kolom scikit-learn.
        self.vocab = sorted(vocab_set)
        self.vocab_index = {kata: i for i, kata in enumerate(self.vocab)}
        self.N = len(corpus)
        self.oov_idf = math.log(1.0 + self.N) + 1.0
        self.idf = {
            kata: math.log((1.0 + self.N) / (1.0 + df[kata])) + 1.0
            for kata in self.vocab
        }

        self.doc_vectors = [self._vectorize_tokens(dokumen.split(), include_oov_norm=False) for dokumen in corpus]
        return self

    def _vectorize_tokens(self, tokens: Iterable[str], include_oov_norm: bool = False) -> list[float]:
        tf = Counter(tokens)
        vektor = [0.0] * len(self.vocab)
        has_match = False
        oov_sq = 0.0

        for kata, count in tf.items():
            tf_val = 1.0 + math.log(count)
            idx = self.vocab_index.get(kata)
            if idx is not None:
                vektor[idx] = tf_val * self.idf[kata]
                has_match = True
            elif include_oov_norm:
                w = tf_val * self.oov_idf
                oov_sq += w * w

        if not has_match:
            return vektor

        norm_sq = sum(x * x for x in vektor) + oov_sq
        norm = math.sqrt(norm_sq)
        if norm > 0.0:
            vektor = [x / norm for x in vektor]
        return vektor

    def transform_vector(self, tokens: list[str] | str, include_oov_norm: bool = True) -> list[float]:
        """Ubah kueri (list token atau string) menjadi vektor TF-IDF ternormalisasi."""
        if not self.vocab and self.N == 0:
            raise ValueError("TfidfBuatan belum dilatih.")
        tok_list = tokens.split() if isinstance(tokens, str) else list(tokens)
        return self._vectorize_tokens(tok_list, include_oov_norm=include_oov_norm)

    def transform(self, tokens: list[str] | str, include_oov_norm: bool = True) -> list[float]:
        """Hitung cosine similarity antara kueri dan seluruh dokumen di korpus."""
        q = self.transform_vector(tokens, include_oov_norm=include_oov_norm)
        return [sum(a * b for a, b in zip(q, dvec)) for dvec in self.doc_vectors]

    @staticmethod
    def cosine_similarity(a: list[float], b: list[float]) -> float:
        """Delegasikan ke fungsi cosine_similarity level modul."""
        return cosine_similarity(a, b)


def fit_transform_with_sklearn(corpus: list[str]) -> tuple:
    """Fit dan transform korpus menggunakan scikit-learn untuk perbandingan verifikasi."""
    vectorizer = SKL_TfidfVectorizer(
        smooth_idf=True,
        sublinear_tf=True,
        token_pattern=r"(?u)\S+",
        lowercase=False,
    )
    matrix = vectorizer.fit_transform(corpus)
    features = vectorizer.get_feature_names_out()
    return matrix, features


def compare_with_sklearn(corpus: list[str], kecil: bool = True) -> float:
    """Kembalikan selisih maksimum elemen vektor antara TfidfBuatan dan scikit-learn."""
    if not corpus:
        return 0.0
    tfidf = TfidfBuatan().fit(corpus)
    matrix_skl, _ = fit_transform_with_sklearn(corpus)
    max_diffs: list[float] = []
    for i in range(len(corpus)):
        our_vec = tfidf.doc_vectors[i]
        skl_row = matrix_skl[i].toarray()[0]
        diffs = [abs(a - b) for a, b in zip(our_vec, skl_row) if not (math.isnan(a) or math.isnan(b))]
        max_diffs.append(max(diffs) if diffs else 0.0)
    return max(max_diffs) if (kecil and max_diffs) else 0.0
