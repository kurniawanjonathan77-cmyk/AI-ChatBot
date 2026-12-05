"""preprocessing.py — Pipeline pra-pemrosesan teks Bahasa Indonesia."""

from __future__ import annotations

import pathlib
import re

BASE_DIR = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

KATA_INGGRIS = {"scam", "airdrop", "wallet", "bitcoin", "ethereum", "token", "coin", "mining"}

# Kata penting domain atau kata dasar pendek yang tidak boleh terpotong oleh stemmer ringan.
PROTECTED_TOKENS = {
    "admin",
    "airdrop",
    "akun",
    "aman",
    "anonim",
    "aparat",
    "aset",
    "bappebti",
    "benar",
    "bitcoin",
    "bodong",
    "bursa",
    "dana",
    "daftar",
    "data",
    "deposit",
    "dompet",
    "dump",
    "edukasi",
    "endorsement",
    "ethereum",
    "fomo",
    "giveaway",
    "harga",
    "iasc",
    "iklan",
    "ilegal",
    "imbal",
    "influencer",
    "investasi",
    "izin",
    "jasa",
    "kabar",
    "kasus",
    "kenal",
    "kripto",
    "koin",
    "kontrak",
    "korban",
    "kunci",
    "lapor",
    "legal",
    "legalitas",
    "likuiditas",
    "login",
    "modal",
    "modus",
    "ojk",
    "pakai",
    "palsu",
    "pasti",
    "penipu",
    "penipuan",
    "phishing",
    "phrase",
    "ponzi",
    "prediksi",
    "private",
    "profit",
    "proyek",
    "pump",
    "rekening",
    "rekomendasi",
    "risiko",
    "romance",
    "rugi",
    "rug",
    "pull",
    "saldo",
    "satgas",
    "scam",
    "seed",
    "sinyal",
    "sipasti",
    "situs",
    "skema",
    "smart",
    "staking",
    "tanda",
    "tautan",
    "telegram",
    "token",
    "trading",
    "transfer",
    "uang",
    "untung",
    "verifikasi",
    "wallet",
    "whitelist",
}

_SUFFIX_KLITIK = ("nya", "lah", "kah", "pun", "ku", "mu")
_SUFFIX_DERIV = ("kan", "an")
_PREFIXES = ("meng", "meny", "men", "mem", "me", "peng", "peny", "pen", "pem", "ber", "ter", "di")
_URL_PROTO_RE = re.compile(r"https?://|www\.", re.IGNORECASE)
_REPEAT_CHAR_RE = re.compile(r"([a-z])\1{2,}")


def _levenshtein(a: str, b: str) -> int:
    """Hitung jarak edit Levenshtein antara dua string."""
    n, m = len(a), len(b)
    if n == 0:
        return m
    if m == 0:
        return n
    prev = list(range(m + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        for j, cb in enumerate(b, 1):
            if ca == cb:
                curr.append(prev[j - 1])
            else:
                curr.append(1 + min(prev[j], curr[-1], prev[j - 1]))
        prev = curr
    return prev[m]


# --- 1. Lowercase, hapus karakter kontrol, rapikan spasi ---
def langkah_1(teks: str) -> str:
    """Huruf kecil, hapus karakter kontrol, dan normalkan spasi."""
    if not teks:
        return ""
    cleaned = teks.lower()
    cleaned = re.sub(r"[\x00-\x1f\x7f]", "", cleaned)
    cleaned = _URL_PROTO_RE.sub(" ", cleaned)
    cleaned = _REPEAT_CHAR_RE.sub(r"\1", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


# --- 2. Hapus tanda baca (pertahankan alfanumerik) ---
def langkah_2(teks: str) -> str:
    """Hapus tanda baca sambil mempertahankan huruf, angka, dan token domain."""
    if not teks:
        return ""
    # Pisahkan simbol selain huruf/angka agar domain atau tanda hubung terpecah rapi menjadi token.
    cleaned = re.sub(r"[^a-z0-9\s]", " ", teks.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


# --- 3. Normalisasi bahasa gaul/singkatan ---
def langkah_3(teks: str, slang_dict: dict) -> str:
    """Ganti kata slang/singkatan ke bentuk baku menggunakan slang_dict."""
    if not teks:
        return ""
    hasil: list[str] = []
    for tok in teks.split():
        mapped = slang_dict.get(tok, tok)
        hasil.extend(str(mapped).split())
    return " ".join(hasil)


# --- 5. Koreksi typo ringan ---
def _suggest_corrections(token: str, vocab: set, max_dist: int = 1) -> list:
    if token in vocab or len(token) < 4:
        return [token]
    suggestions = []
    for candidate in vocab:
        if abs(len(candidate) - len(token)) <= max_dist:
            dist = _levenshtein(token, candidate)
            if dist <= max_dist:
                suggestions.append((dist, candidate))
    suggestions.sort()
    return [cand for _, cand in suggestions] if suggestions else [token]


def langkah_5(teks: str, vocab: set, stopwords: set | None = None) -> str:
    """Koreksi typo ringan berbasis Levenshtein (jarak 1) terhadap vocab."""
    if not teks or not vocab:
        return teks
    known = vocab | stopwords if stopwords else vocab
    hasil = []
    for tok in teks.split():
        if tok in known or len(tok) < 4 or tok.isdigit():
            hasil.append(tok)
        else:
            corrected = _suggest_corrections(tok, vocab, max_dist=1)
            hasil.append(corrected[0] if corrected else tok)
    return " ".join(hasil)


# --- 6. Hapus stopword ---
def langkah_6(teks: str, stopwords: set) -> str:
    """Hapus kata stopword dari teks yang sudah ternormalisasi."""
    if not teks:
        return ""
    tokens = teks.split()
    hasil = [t for t in tokens if t not in stopwords]
    # Pertahankan token asli jika semua kata berupa stopword (misal sapaan sangat pendek).
    return " ".join(hasil if hasil else tokens)


# --- 7. Stemming ringan ---
def _strip_imbuhan(token: str) -> str:
    if len(token) <= 4 or token in PROTECTED_TOKENS or token.isdigit():
        return token

    word = token
    for suf in _SUFFIX_KLITIK:
        if word.endswith(suf) and len(word) - len(suf) >= 4:
            word = word[: -len(suf)]
            break

    if word in PROTECTED_TOKENS or len(word) <= 4:
        return word

    for pref in _PREFIXES:
        min_root = 5 if pref == "di" else 4
        if word.startswith(pref) and len(word) - len(pref) >= min_root:
            candidate = word[len(pref) :]
            if pref in ("meny", "peny") and not candidate.startswith("s"):
                candidate = "s" + candidate
            elif pref in ("men", "pen") and candidate.startswith(("a", "i", "u", "e", "o")):
                candidate = "t" + candidate
            word = candidate
            break

    if word in PROTECTED_TOKENS or len(word) <= 4:
        return word

    for suf in _SUFFIX_DERIV:
        if word.endswith(suf) and len(word) - len(suf) >= 4:
            word = word[: -len(suf)]
            break

    return word


def stemming_sedikit(token: str) -> str:
    """Stemmer ringan dan konservatif untuk token Bahasa Indonesia."""
    stem = _strip_imbuhan(token)
    return stem if len(stem) >= 4 else token


def langkah_7(teks: str) -> str:
    """Terapkan stemming ringan ke setiap token."""
    if not teks:
        return ""
    tokens = teks.split()
    return " ".join(stemming_sedikit(t) for t in tokens)


# --- Pipeline utama ---
def preprocess(
    teks: str,
    slang_dict: dict,
    stopwords_set: set,
    vocab: set | None = None,
    use_typo_correction: bool = False,
) -> dict:
    """Jalankan seluruh pipeline preprocessing dan kembalikan jejak tiap langkah."""
    s1 = langkah_1(teks)
    s2 = langkah_2(s1)
    s3 = langkah_3(s2, slang_dict)
    s5 = langkah_5(s3, vocab, stopwords_set) if (use_typo_correction and vocab) else s3
    s6 = langkah_6(s5, stopwords_set)
    s7 = langkah_7(s6)
    return {
        "awal": teks,
        "setelah_1": s1,
        "setelah_2": s2,
        "setelah_3": s3,
        "setelah_5": s5,
        "setelah_6": s6,
        "setelah_7": s7,
        "tokens": s7.split() if s7 else [],
    }
