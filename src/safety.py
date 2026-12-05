"""safety.py — Deteksi data sensitif, masking, penolakan rekomendasi, dan analisis risiko pesan."""

from __future__ import annotations

import re

# Kata kunci yang biasa menyertai kredensial sensitif
_SENSITIVE_PHRASE_RE = re.compile(
    r"\b(seed\s*phrase|private\s*key|recovery\s*phrase|kata\s*sandi|password|pin|otp)\b",
    re.IGNORECASE,
)
_HEX64_RE = re.compile(r"\b(?:0x)?[0-9a-f]{64}\b", re.IGNORECASE)
_DIGIT_CODE_RE = re.compile(r"\b\d{4,8}\b")
_SECRET_ASSIGN_RE = re.compile(
    r"\b(?:kata\s*sandi|password|pass|pin|otp|private\s*key|seed\s*phrase)\s*(?:[:=]|adalah|saya|nya)?\s*([a-z0-9!@#$%^&*_\-]{6,})\b",
    re.IGNORECASE,
)

# Stopword/kata pertanyaan umum untuk membedakan kalimat biasa vs urutan 12/24 kata seed phrase.
_COMMON_ID_WORDS = {
    "apa",
    "apakah",
    "bagaimana",
    "bagian",
    "boleh",
    "bisa",
    "cara",
    "dan",
    "dari",
    "dengan",
    "di",
    "itu",
    "ini",
    "jangan",
    "jika",
    "kalau",
    "kami",
    "kamu",
    "kapan",
    "karena",
    "ke",
    "kenapa",
    "kita",
    "kalau",
    "kripto",
    "mau",
    "minta",
    "ojk",
    "atau",
    "pada",
    "penipuan",
    "saya",
    "seperti",
    "siapa",
    "sudah",
    "tapi",
    "tentang",
    "tidak",
    "untuk",
    "yang",
}


def _find_mnemonic_span(pesan: str) -> tuple[int, int] | None:
    """Deteksi urutan 12 atau 24 kata huruf kecil berurutan tanpa stopword/kata tanya umum."""
    tokens_with_span = [(m.group(0), m.start(), m.end()) for m in re.finditer(r"\S+", pesan)]
    run: list[tuple[str, int, int]] = []

    def _valid_run(items: list[tuple[str, int, int]]) -> tuple[int, int] | None:
        if len(items) in (12, 24) or len(items) >= 12:
            return items[0][1], items[-1][2]
        return None

    for tok, start, end in tokens_with_span:
        if re.fullmatch(r"[a-z]{3,10}", tok) and tok not in _COMMON_ID_WORDS:
            run.append((tok, start, end))
        else:
            span = _valid_run(run)
            if span:
                return span
            run = []
    return _valid_run(run)


def check_sensitive(pesan: str) -> tuple[bool, str, str]:
    """Deteksi data sensitif dan kembalikan (terdeteksi, tipe, teks_termasking)."""
    if not pesan:
        return False, "", ""

    masked = pesan
    detected_types: list[str] = []

    # (b) String heksadesimal 64 karakter (private key mentah)
    if _HEX64_RE.search(masked):
        detected_types.append("heksadesimal_64")
        masked = _HEX64_RE.sub("[DISENSOR]", masked)

    # (c) Pola 12 atau 24 kata huruf kecil berurutan tanpa stopword umum
    mnemonic_span = _find_mnemonic_span(pesan)
    if mnemonic_span is not None:
        detected_types.append("seed_phrase_12_24")
        s_idx, e_idx = mnemonic_span
        masked = pesan[:s_idx] + "[DISENSOR]" + pesan[e_idx:]

    # (a) Frasa sensitif bersama kode OTP 4-8 digit atau token sandi/kunci panjang
    if _SENSITIVE_PHRASE_RE.search(pesan):
        has_digits = bool(_DIGIT_CODE_RE.search(pesan))
        has_long_secret = False
        for m in _SECRET_ASSIGN_RE.finditer(pesan):
            secret_val = m.group(1)
            if secret_val.lower() not in _COMMON_ID_WORDS and (
                len(secret_val) >= 8 or any(ch.isdigit() for ch in secret_val)
            ):
                has_long_secret = True
                masked = masked.replace(secret_val, "[DISENSOR]")

        if has_digits:
            # Kecualikan frasa edukasi standar seperti "12 kata" atau "24 kata" atau "157"
            for dmatch in _DIGIT_CODE_RE.finditer(pesan):
                code = dmatch.group(0)
                if code not in {"2025", "2026"}:
                    detected_types.append("otp_atau_pin")
                    masked = re.sub(rf"\b{re.escape(code)}\b", "[DISENSOR]", masked)
        elif has_long_secret:
            detected_types.append("kredensial_rahasia")

    if not detected_types:
        return False, "", pesan

    return True, detected_types[0], masked


def mask_sensitive(pesan: str) -> str:
    """Kembalikan teks dengan data sensitif tersensor sebagai [DISENSOR]."""
    terdeteksi, _, masked = check_sensitive(pesan)
    return masked if terdeteksi else pesan


def penolakan_aman_pesan() -> str:
    """Pesan penolakan sopan untuk permintaan rekomendasi beli/jual/prediksi harga."""
    return (
        "Maaf, saya tidak memberikan rekomendasi beli/jual atau prediksi harga. "
        "Untuk informasi edukasi tentang cara memeriksa legalitas platform, "
        "silakan cek daftar resmi OJK di ojk.go.id atau Satgas PASTI di sipasti.ojk.go.id."
    )


_RISK_RULES: list[tuple[str, int, re.Pattern[str], str]] = [
    (
        "Permintaan Seed Phrase / Private Key / OTP",
        40,
        re.compile(r"\b(seed\s*phrase|private\s*key|12\s*kata|24\s*kata|otp|pin)\b", re.IGNORECASE),
        "Layanan resmi dan OJK tidak pernah meminta seed phrase, private key, atau kode OTP.",
    ),
    (
        "Janji Profit Tetap / Pasti Untung / Tanpa Risiko",
        30,
        re.compile(r"\b(pasti\s*(untung|profit|cuan)|profit\s*tetap|dijamin\s*(untung|aman)|tanpa\s*risiko|anti\s*rugi)\b", re.IGNORECASE),
        "Pasar kripto berfluktuasi; janji profit tetap atau tanpa risiko adalah ciri kuat investasi bodong/Ponzi.",
    ),
    (
        "Skema Kirim Dulu Dapat Berlipat (Giveaway/Airdrop Palsu)",
        30,
        re.compile(r"\b(kirim\s*dulu|transfer\s*dulu|biaya\s*gas|fee\s*pemulihan|recovery\s*dana|berlipat)\b", re.IGNORECASE),
        "Jangan pernah mentransfer uang atau kripto lebih dulu untuk mencairkan hadiah atau memulihkan dana.",
    ),
    (
        "Transfer ke Rekening Pribadi atau Dompet Perorangan",
        25,
        re.compile(r"\b(rekening\s*pribadi|rek\s*pribadi|transfer\s*ke\s*admin|rekening\s*admin)\b", re.IGNORECASE),
        "Platform berizin resmi menggunakan rekening terpisah atas nama perusahaan, bukan rekening perorangan.",
    ),
    (
        "Tekanan Waktu / Kelangkaan Semu / FOMO",
        18,
        re.compile(r"\b(slot\s*terbatas|hari\s*ini\s*terakhir|buruan\s*beli|fomo|sebelum\s*terbang|kesempatan\s*terakhir)\b", re.IGNORECASE),
        "Pelaku penipuan sering memicu kepanikan agar korban tidak sempat memeriksa legalitas.",
    ),
    (
        "DM Admin/CS Tak Diminta atau Ajakan Grup Sinyal",
        20,
        re.compile(r"\b(admin\s*dm|cs\s*minta|grup\s*sinyal|beli\s*serentak|beli\s*massal|pump)\b", re.IGNORECASE),
        "Admin dan CS resmi tidak pernah menghubungi lewat pesan pribadi terlebih dahulu.",
    ),
    (
        "Klaim Izin Usang / Mengurus Izin OJK",
        18,
        re.compile(r"\b(bappebti|sedang\s*urus\s*izin|sedang\s*mengurus\s*izin|izin\s*luar\s*negeri)\b", re.IGNORECASE),
        "Pengawasan aset kripto telah beralih ke OJK; klaim sedang mengurus izin bukan bukti legalitas.",
    ),
]


def analyze_message_risk(pesan: str) -> dict:
    """Analisis tingkat risiko penipuan pada sebuah kalimat penawaran/pesan secara offline."""
    text = (pesan or "").strip()
    if not text:
        return {
            "skor_risiko": 0,
            "tingkat": "KOSONG",
            "indikator": [],
            "data_sensitif": False,
            "pesan_sensor": "",
            "saran": "Masukkan teks penawaran, tautan, atau pesan mencurigakan untuk dianalisis.",
        }

    sens, sens_type, masked = check_sensitive(text)
    score = 35 if sens else 0
    indikator: list[dict[str, str]] = []

    if sens:
        indikator.append(
            {
                "kategori": f"Kebocoran Data Sensitif ({sens_type})",
                "penjelasan": "Pesan mengandung pola kredensial rahasia. Jangan bagikan ke siapa pun dan segera hapus pesan.",
            }
        )

    for label, weight, pattern, note in _RISK_RULES:
        if pattern.search(text):
            score += weight
            indikator.append({"kategori": label, "penjelasan": note})

    score = min(100, score)
    if score >= 55:
        tingkat = "TINGGI"
        saran = (
            "Waspada tinggi! Terdapat indikasi kuat modus penipuan kripto. "
            "Hentikan transfer atau klik tautan, lalu cek entitas di ojk.go.id dan sipasti.ojk.go.id."
        )
    elif score >= 20:
        tingkat = "SEDANG"
        saran = (
            "Terdeteksi beberapa sinyal kehati-hatian. Pastikan legalitas platform di daftar resmi OJK "
            "dan jangan menyerahkan data pribadi atau melakukan transfer tergesa-gesa."
        )
    else:
        tingkat = "RENDAH"
        saran = (
            "Tidak ditemukan pola red flag kata kunci yang mencolok, namun tetap terapkan prinsip 2L (Legal & Logis) "
            "dan verifikasi ke ojk.go.id sebelum bertransaksi."
        )

    return {
        "skor_risiko": score,
        "tingkat": tingkat,
        "indikator": indikator,
        "data_sensitif": sens,
        "pesan_sensor": masked,
        "saran": saran,
    }
