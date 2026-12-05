#!/usr/bin/env python3
"""Modul TF-IDF Calculator untuk kalkulasi kemiripan dokumen.

Menyediakan kalkulator TF-IDF sederhana menggunakan Python stdlib
tanpa dependency luar seperti scikit-learn.

Fitur:
- vectorize(): Mengubah teks menjadi vektor TF-IDF
- cosine_similarity(): Menghitung kemiripan kosinus antara dua vektor
- fit(): Melatih calculator dengan daftar dokumen

Tidak menggunakan library ML eksternal.
"""


class TFIDFCalculator:
    """Calculator TF-IDF sederhana."""

    def __init__(self, documents=None):
        """Inisialisasi calculator.

        Args:
            documents: List of str, daftar dokumen untuk melatih IDF.
                       Jika None, calculator kosong dan harus di-fit manual.
        """
        self.documents = documents or []
        self.vocabulary = None
        self.idf = None
        self._trained = False

    def _tokenize(self, text):
        """Tokenisasi sederhana: lowercase + split berdasarkan spasi."""
        if not text:
            return []
        return text.lower().split()

    def fit(self, documents):
        """Latih calculator dengan daftar dokumen untuk menghitung IDF.

        Args:
            documents: List of str
        """
        self.documents = documents
        self._build_vocabulary()
        self._compute_idf()
        self._trained = True

    def _build_vocabulary(self):
        """Bangun vocabulary dari semua dokumen."""
        all_tokens = set()
        for doc in self.documents:
            tokens = self._tokenize(doc)
            all_tokens.update(tokens)
        self.vocabulary = sorted(all_tokens)

    def _compute_idf(self):
        """Hitung Inverse Document Frequency."""
        num_docs = len(self.documents)
        if num_docs == 0:
            self.idf = {}
            return

        # Hitung berapa dokumen yang mengandung setiap kata
        doc_freq = defaultdict(int)
        for doc in self.documents:
            tokens = set(self._tokenize(doc))
            for token in tokens:
                doc_freq[token] += 1

        # Rumus IDF: log(N / (1 + df))
        self.idf = {
            term: __import__("math").log(num_docs / (1 + freq))
            for term, freq in doc_freq.items()
        }

    def vectorize(self, text):
        """Mengubah teks menjadi vektor TF-IDF.

        Args:
            text: String teks

        Returns:
            dict mapping term -> tf-idf score, atau None jika belum dilatih
        """
        if not self._trained:
            return None

        tokens = self._tokenize(text)
        if not tokens:
            return {}

        # Hitung frequency term di dokumen ini
        term_freq = defaultdict(int)
        for token in tokens:
            term_freq[token] += 1

        # Normalisasi TF (total token)
        total = max(len(tokens), 1)
        for key in term_freq:
            term_freq[key] /= total

        # Bangun vektor TF-IDF
        vector = {}
        for term, tf in term_freq.items():
            if term in self.idf:
                vector[term] = tf * self.idf[term]

        return vector

    @staticmethod
    def cosine_similarity(vec1, vec2):
        """Hitung kemiripan kosinus antara dua vektor TF-IDF.

        Args:
            vec1: dict {term: score}
            vec2: dict {term: score}

        Returns:
            float antara 0 dan 1, di mana 1 = identik, 0 = tidak ada yang sama
        """
        if not vec1 or not vec2:
            return 0.0

        # Hitung dot product
        terms = set(vec1.keys()) | set(vec2.keys())
        dot_product = sum(vec1.get(t, 0) * vec2.get(t, 0) for t in terms)

        # Hitung magnitude (norm)
        mag1 = sum(vec1.get(t, 0) ** 2 for t in terms) ** 0.5
        mag2 = sum(vec2.get(t, 0) ** 2 for t in terms) ** 0.5

        if mag1 == 0 or mag2 == 0:
            return 0.0

        return dot_product / (mag1 * mag2)


# Contoh penggunaan
if __name__ == "__main__":
    # Contoh data latih
    dokumen = [
        "Akan naik ga Bitcoin esok?",
        "Likuiditas dicuri ka?",
        "Jangan berikan seed phrase aku!",
        "Profit dijamin terus kan?",
        "Cek legalitas platform dong?",
    ]

    calc = TFIDFCalculator()
    calc.fit(dokumen)

    # Uji vektorisasi
    uji = "Akan naik Bitcoin esok?"
    vektor = calc.vectorize(uji)
    print(f"Vektor untuk '{uji}': {vektor}")

    # Uji kemiripan
    uji2 = "Akan naik Bitcoin esok?"
    skor = calc.cosine_similarity(vektor, calc.vectorize(uji2))
    print(f"Kemiripan dengan '{uji2}': {skor:.4f}")