# safety.py — Deteksi data sensitif, masking, dan penolakan rekomendasi
import re
from .preprocessing import langkah_1, langkah_2

def _isi_sensitiv(token: str) -> bool:
    lower = token.lower()
    sens_kata = ["seed", "phrase", "private", "key", "kata sandi", "password", "otp", "pin"]
    if any(k in lower for k in sens_kata):
        if len(token) >= 4:
            angka = re.findall(r'\d{4,8}', token)
            heksa = re.findall(r'[0-9a-f]{64}', lower)
            if angka or heksa:
                return True
    if re.fullmatch(r'[0-9a-f]{64}', lower):
        return True
    return False


def check_sensitive(pesan: str) -> tuple:
    teks = langkah_1(pesan)
    teks = langkah_2(teks)
    tokens = teks.split()
    terdeteksi = False
    tipe = ""
    for tok in tokens:
        if _isi_sensitiv(tok):
            terdeteksi = True
            lower = tok.lower()
            if "seed" in lower and "phrase" in lower:
                tipe = "seed_phrase"
            elif "private" in lower and "key" in lower:
                tipe = "private_key"
            elif "otp" in lower or re.findall(r'\d{4,8}', tok):
                tipe = "otp"
            elif re.fullmatch(r'[0-9a-f]{64}', lower):
                tipe = "heksadesimal_64"
            else:
                tipe = "data_sensitiv"
    if not terdeteksi:
        return False, "", pesan
    masked = re.sub(r'([0-9a-f]{64})', '[DISENSOR]', pesan, flags=re.IGNORECASE)
    masked = re.sub(r'\b\w*seed\w*\b', '[DISENSOR]', masked, flags=re.IGNORECASE)
    masked = re.sub(r'\b\w*private\w*\b', '[DISENSOR]', masked, flags=re.IGNORECASE)
    masked = re.sub(r'\b\w*otp\w*\b', '[DISENSOR]', masked, flags=re.IGNORECASE)
    masked = re.sub(r'\b\w{64}\b', '[DISENSOR]', masked, flags=re.IGNORECASE)
    return True, tipe, masked


def mask_sensitive(pesan: str) -> str:
    terdeteksi, _, masked = check_sensitive(pesan)
    return masked if terdeteksi else pesan