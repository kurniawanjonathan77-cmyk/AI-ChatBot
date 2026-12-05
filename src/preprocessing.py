#!/usr/bin/env python3
"""Modul Pra-pemrosesan Teks (Preprocessing) untuk NLP.

Menyediakan fungsi dasar untuk membersihkan dan memproses teks Indonesia,
termasuk tokenisasi, penghapusan stopword, dan pembersihan slang.

Tidak menggunakan library eksternal (hanya Python stdlib).
"""

import re

# Kata kerja stopword Indonesia umum
STOPWORDS_ID = set([
    "yang", "dan", "ini", "adalah", "untuk", "dengan", "sebagai", "pada",
    "dalam", "bisa", "saya", "kamu", "ia", "kami", "anda", "mereka",
    "untuk", "oleh", "sekitar", "sebelum", "setelah", "kira", "kemungkinan"
])

# Kamus slang ke Baku Indonesia (sederhana)
SLANG_DICT = {
    "gak": "tidak",
    "ga": "tidak",
    "gue": "saya",
    "gua": "saya",
    " kamu": "anda",
    "aja": "saja",
    "dong": "",
    "aja": "saja",
}


def load_stopwords():
    """Mengembalikan set kata stopword Indonesia."""
    return STOPWORDS_ID


def load_slang_dict():
    """Mengembalikan kamus slang ke baku."""
    return SLANG_DICT


def preprocess_text(text, language="id", return_tokens=True):
    """Melakukan pra-pemrosesan teks.

    Langkah-langkah:
    1. Lowercase
    2. Hapus karakter non-alfabetik (kecuali spasi)
    3. Tokenisasi (split)
    4. Hapus stopword
    5. Bersihkan slang

    Args:
        text: Kalimat/input teks
        language: Bahasa ("id" untuk Indonesia)
        return_tokens: Jika True, kembalikan daftar token.
                       Jika False, kembalikan kalimat sudah dibersihkan.

    Returns:
        Jika return_tokens=True: list of str (token)
        Jika return_tokens=False: str (kalimat dibersihkan)
    """
    if not text:
        return [] if return_tokens else ""

    # 1. Lowercase
    text = text.lower()

    # 2. Hapus karakter non-alfabetik (selain spasi)
    text = re.sub(r"[^a-z0-9\s]", " ", text)

    # 3. Tokenisasi (split berdasarkan spasi)
    tokens = text.split()

    # 4. Hapus stopword
    stopwords = STOPWORDS_ID if language == "id" else set()
    tokens = [t for t in tokens if t not in stopwords and len(t) > 1]

    # 5. Bersihkan slang (optionally - skipped here for simplicity)
    # tokens = [SLANG_DICT.get(t, t) for t in tokens]

    if return_tokens:
        return tokens
    else:
        return " ".join(tokens)


def preprocess_for_intent(text):
    """Pra-pemrosesan khusus untuk deteksi intent.

    Mengembalikan struktur yang digunakan oleh DialogManager.

    Returns:
        dict dengan kunci: 'tokens', 'text_bersih'
    """
    text_bersih = text.lower().strip()
    tokens = preprocess_text(text, language="id", return_tokens=True)
    return {"tokens": tokens, "text_bersih": text_bersih}


# Contoh penggunaan (bisa dihapus jika tidak diperlukan)
if __name__ == "__main__":
    uji = "Hello bot apa kabar"
    hasil = preprocess_for_intent(uji)
    print(f"Input: {uji}")
    print(f"Tokens: {hasil['tokens']}")
    print(f"Text bersih: {hasil['text_bersih']}")