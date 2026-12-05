#!/usr/bin/env python3
"""Modul Dialog Manager untuk AI Chatbot Anti-Penipuan Kripto.

Menggunakan pendekatan rule-based dengan TF-IDF untuk mendeteksi intent
dari input pengguna dan mengembalikan respons serta analisis risiko.

Fitur utama:
- Deteksi intent berdasarkan kombinasi keyword matching dan TF-IDF cosine similarity
- Kebijakan ambang (T_HIGH, T_LOW, MARGIN) untuk jawab/klarifikasi/fallback
- Penolakan aman terhadap rekomendasi investasi
- Pengecekan data sensitif (seed phrase, private key, OTP, heksadesimal 64 char)
- Penyimpanan state konteks last_intent untuk konteks lanjutan
- Masking data sensitif di riwayat
"""

import json
import random
import re
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

import pathlib

try:
    from .preprocessing import preprocess_text, load_stopwords, load_slang_dict
    from .tfidf import TFIDFCalculator
except ImportError:
    from preprocessing import preprocess_text, load_stopwords, load_slang_dict
    from tfidf import TFIDFCalculator


class DialogManager:
    """Manager dialog yang mengolah input pengguna dan menentukan respons."""

    # Klasifikasi kebijakan ambang (dapat diubah lewat config)
    T_HIGH: float = 0.6  # skor tertinggi minimal untuk menjawab langsung
    T_LOW: float = 0.3   # di bawah ini → fallback
    MARGIN: float = 0.15  # jika selisih skor #1 dan #2 < MARGIN → klarifikasi

    def __init__(self):
        self.intents_data = None
        self.tfidf = None
        self.last_intent: Optional[str] = None
        self._history: List[Dict[str, Any]] = []
        self._sensitive_data_masked: bool = True

        self._load_resources()

    def _load_resources(self):
        """Memuat data intent dan kalkulator TF-IDF."""
        project_root = pathlib.Path(__file__).parent.parent
        intents_path = project_root / "data" / "intents.json"
        kalimat_latih = []

        if intents_path.exists():
            with open(intents_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.intents_data = data["intents"]
            for intent in self.intents_data:
                for kalimat in intent.get("contoh_kalimat", []):
                    kalimat_latih.append(kalimat)
        else:
            self.intents_data = []

        if kalimat_latih:
            self.tfidf = TFIDFCalculator(kalimat_latih)

        # Load stopwords and slang dict
        self.stopwords = load_stopwords()
        self.slang_dict = load_slang_dict()

    def reset(self):
        """Reset state dialog (dipanggil antar-giliran baru)."""
        self.last_intent = None
        # Bisa juga membersihkan history jika dibutuhkan
        # self._history = []

    def proses(self, user_text: str, data: Any = None) -> Dict[str, Any]:
        """Proses input pengguna dan hasilkan respons.

        Args:
            user_text: Kalimat dari pengguna
            data: Data tambahan (opsional)

        Returns:
            dict dengan kunci: jenis, pesan, intent, skor_top3, jejak_preprocessing, sumber
        """
        if not user_text:
            return {
                "jenis": "error",
                "pesan": "Silakan ketik pesan terlebih dahulu.",
                "intent": None,
                "skor_top3": [],
                "jejak_preprocessing": [],
                "sumber": [],
            }

        # Langkah pra-pemrosesan
        jejak = []

        # 1. Normalisasi dasar
        text_bersih = user_text.lower().strip()
        jejak.append(("normalisasi", text_bersih))

        # 2. Preprocessing (tokenisasi, stopword removal, slang cleaning, stemming)
        try:
            tokens = preprocess_text(
                user_text, language="id", return_tokens=True,
                stopwords=self.stopwords, slang_dict=self.slang_dict,
            )
            jejak.append(("tokenisasi", tokens))
        except Exception as e:
            tokens = text_bersih.split()
            jejak.append(("tokenisasi_error", str(e)))

        # 3. Deteksi intent menggunakan kombinasi:
        #    - Keyword matching sederhana (dari daftar kata kunci tiap intent)
        #    - TF-IDF similarity
        #    - Pattern rules (data sensitif, rekomendasi investasi)
        intent, skor = self._deteksi_intent(tokens, text_bersih)

        # 4. Ambil top 3 skor
        skor_top3 = self._ambil_top3(skor)

        # 5. Ambil sumber faktas jika ada intent yang terdeteksi
        sumber = self._ambil_sumber(intent) if intent else []

        # 6. Periksa data sensitif sebelum membuat respons
        sensitive_flag = False
        if any(k in text_bersih for k in ["seed phrase", "private key", "12 kata", "12 kata kunci"]):
            sensitive_flag = True

        # 7. Buat respons pesan
        pesan_dasar = self._buat_jawaban(intent) if intent else None

        # 8. Terapkan kebijakan ambang (T_HIGH, T_LOW, MARGIN)
        hasil = self._terapkan_kebijakan(
            intent, skor_top3, skor, text_bersih, pesan_dasar
        )

        # 9. Perbarui last_intent jika jawaban langsung diberikan
        if hasil["jenis"] == "jawab" and intent:
            self.last_intent = intent

        # 10. Tambah ke history (dengan masking data sensitif)
        entry = {
            "input": user_text,
            "output": hasil["pesan"],
            "intent": intent,
            "jenis": hasil["jenis"],
        }
        # Masking data sensitif di history
        if sensitive_flag:
            entry["input"] = re.sub(
                r"seed phrase\s*[=:]?\s*\S+|private key\s*[=:]?\s*\S+|[0-9a-fA-F]{64}",
                "[DISENSOR]",
                entry["input"],
            )
        self._history.append(entry)

        return hasil

    def _deteksi_intent(self, tokens: List[str], text_bersih: str) -> Tuple[Optional[str], Dict[str, float]]:
        """Deteksi intent dari tokens dan teks asli.

        Returns:
            (intent_id, dict_of_score_per_intent)
        """
        if not self.intents_data:
            return None, {}

        skor = defaultdict(float)
        token_set = set(tokens)

        # --- Method 1: Keyword matching sederhana ---
        for intent in self.intents_data:
            id_ = intent["intent_id"]
            # Cek keyword kunci dari contoh kalimat
            contoh = intent.get("contoh_kalimat", [])
            for kalimat in contoh:
                kalimat_lower = kalimat.lower()
                # Cek seberapa banyak kata dari kalimat yang cocok
                kata_kalimat = set(kalimat_lower.split())
                if kata_kalimat:
                    overlap = len(token_set.intersection(kata_kalimat))
                    # Normalisasi dengan total kata di kalimat
                    skor[id_] += overlap / max(len(kata_kalimat), 1)

        # --- Method 2: TF-IDF similarity ---
        if self.tfidf:
            try:
                query_vec = self.tfidf.vectorize(text_bersih)
                if query_vec is not None:
                    for intent in self.intents_data:
                        id_ = intent["intent_id"]
                        # Pilih salah satu kalimat contoh acak atau pertama
                        kalimat_contoh = intent.get("contoh_kalimat", [""])[0]
                        doc_vec = self.tfidf.vectorize(kalimat_contoh)
                        if doc_vec is not None:
                            similar = self.tfidf.cosine_similarity(
                                query_vec, doc_vec
                            )
                            skor[id_] += similar * 0.5  # bobot lebih rendah
            except Exception:
                pass

        # --- Method 3: Pattern rules untuk kasus khusus ---
        # Deteksi seed phrase request
        if any(k in text_bersih for k in ["seed phrase", "private key"]):
            # Prioritize seed_phrase_keamanan jika ada
            if any(i["intent_id"] == "seed_phrase_keamanan" for i in self.intents_data):
                skor["seed_phrase_keamanan"] += 1.0

        # Deteksi rug pull / pump dump keywords
        if any(k in text_bersih for k in ["rug pull", "rug", "pump", "dump", "likuiditas"]):
            if any(i["intent_id"] in ["rug_pull", "pump_dump"] for i in self.intents_data):
                skor["rug_pull"] += 0.8
                skor["pump_dump"] += 0.8

        # Deteksi phishing
        if any(k in text_bersih for k in ["tautan", "link", "domain", "situs palsu", "phishing"]):
            if any(i["intent_id"] == "phishing_situs_palsu" for i in self.intents_data):
                skor["phishing_situs_palsu"] += 0.9

        # Deteksi giveaway airdrop
        if any(k in text_bersih for k in ["giveaway", "airdrop", "kirim dulu", "dapet lipat"]):
            if any(i["intent_id"] == "giveaway_airdrop_palsu" for i in self.intents_data):
                skor["giveaway_airdrop_palsu"] += 0.9

        # Deteksi investasi bodong
        if any(k in text_bersih for k in ["profit dijamin", "5% tiap minggu", "modal kecil hasil besar", "beban rugi"]):
            if any(i["intent_id"] == "investasi_bodong" for i in self.intents_data):
                skor["investasi_bodong"] += 0.85

        # Deteksi romance pig butchering
        if any(k in text_bersih for k in ["kenalan", "media sosial", "modal ke orang", "bareng", "teman baru"]):
            if any(i["intent_id"] == "romance_pig_butchering" for i in self.intents_data):
                skor["romance_pig_butchering"] += 0.8

        # Deteksi penyamaran admin CS
        if any(k in text_bersih for k in ["admin cs", "bantu lap", "pemulihan dana", "dm minta", "bantuan transfer"]):
            if any(i["intent_id"] == "penyamaran_admin_cs" for i in self.intents_data):
                skor["penyamaran_admin_cs"] += 0.85

        # Deteksi FOMO endorsement
        if any(k in text_bersih for k in ["influencer", "fomo", "pastinya naik", "koin ini naik"]):
            if any(i["intent_id"] == "endorsement_influencer_fomo" for i in self.intents_data):
                skor["endorsement_influencer_fomo"] += 0.8

        # Deteksi red flag umum
        if any(k in text_bersih for k in ["profit terus", "tidak ada risiko", "tekanan waktu", "slot terbatas"]):
            if any(i["intent_id"] == "red_flag_umum" for i in self.intents_data):
                skor["red_flag_umum"] += 0.8

        # Deteksi legalitas platform
        if any(k in text_bersih for k in ["legal", "OJK", "whitelist", "regulasi", "sipasti"]):
            if any(i["intent_id"] == "cek_legalitas_platform" for i in self.intents_data):
                skor["cek_legalitas_platform"] += 0.8

        # Deteksi minta rekomendasi trading
        if any(k in text_bersih for k in ["mau beli", "mau jual", "prediksi harga", "target untung", "sinyal beli", "sinyal jual"]):
            if any(i["intent_id"] == "minta_rekomendasi_trading" for i in self.intents_data):
                skor["minta_rekomendasi_trading"] += 0.8

        # Jika tidak ada intent yang strongly cocok, anggap ood/ambigu
        max_score = max(skor.values()) if skor else 0
        if max_score < 0.2:
            # Cek apakah mirip dengan salah satu tapi skor rendah
            return None, dict(skor)

        # Urutkan berdasarkan skor
        sorted_intents = sorted(skor.items(), key=lambda x: x[1], reverse=True)
        top_intent = sorted_intents[0][0] if sorted_intents else None

        return top_intent, dict(skor)

    def _ambil_top3(self, skor: Dict[str, float]) -> List[Tuple[str, float]]:
        """Ambil top 3 intent berdasarkan skor."""
        sorted_items = sorted(skor.items(), key=lambda x: x[1], reverse=True)
        return sorted_items[:3]

    def _ambil_sumber(self, intent_id: str) -> List[str]:
        """Ambil sumber faktas untuk intent tertentu."""
        if not intent_id or not self.intents_data:
            return []

        for intent in self.intents_data:
            if intent["intent_id"] == intent_id:
                return intent.get("sumber", [])

        return []

    def _terapkan_kebijakan(
        self,
        intent: Optional[str],
        skor_top3: List[Tuple[str, float]],
        skor: Dict[str, float],
        text_bersih: str,
        pesan_dasar: str,
    ) -> Dict[str, Any]:
        """Terapkan kebijakan ambang (T_HIGH, T_LOW, MARGIN).

        Logika keputusan (urut):
        1. skor_top1 < T_LOW → fallback
        2. skor_top1 ≥ T_LOW dan (top1 − top2) < MARGIN → klarifikasi
        3. Selainnya → jawab dengan intent top1
        """

        if not skor:
            return {
                "jenis": "fallback",
                "pesan": pesan_dasar
                or "Maaf, saya belum mengerti maksud Anda. Bisa Anda jelaskan lebih detail tentang pertanyaan terkait investasi atau keamanan kripto?",
                "intent": None,
                "skor_top3": [],
                "jejak_preprocessing": [],
                "sumber": [],
            }

        skor_top1, skor_1_name = skor_top3[0] if skor_top3 else (0, "")
        skor_top2 = skor_top3[1][1] if len(skor_top3) > 1 else 0

        # Kasus 1: skor terendah dari ambang bawah
        if skor_top1 < self.T_LOW:
            return {
                "jenis": "fallback",
                "pesan": pesan_dasar
                or "Maaf, saya belum mengerti maksud Anda. Bisa Anda jelaskan lebih detail tentang pertanyaan terkait investasi atau keamanan kripto?",
                "intent": None,
                "skor_top3": skor_top3,
                "jejak_preprocessing": [],
                "sumber": self._ambil_sumber(None),
            }

        # Kasus 2: ada gap antara top 1 dan top 2 lebih kecil dari MARGIN → klarifikasi
        if (skor_top1 - skor_top2) < self.MARGIN:
            # Tampilkan 2 pilihan intent teratas
            opsi_1 = skor_1_name
            opsi_2 = skor_top3[1][0] if len(skor_top3) > 1 else "selain itu"

            # Cek apakah salah satu dari pilihan adalah intent rekomendasi (ditolak aman)
            if opsi_2 == "minta_rekomendasi_trading":
                # Ganti dengan intent kedua yang valid lainnya
                opsi_2 = skor_top3[2][0] if len(skor_top3) > 2 else "informasi lebih lanjut"

            return {
                "jenis": "konteks_lanjutan",
                "pesan": f"Maaf, ada dua topik yang bisa saya bantu: '{opsi_1}' atau '{opsi_2}'. Dari keduanya, yang mana yang Anda maksud?",
                "intent": None,
                "skor_top3": skor_top3,
                "jejak_preprocessing": [],
                "sumber": self._ambil_sumber(None),
            }

        # Kasus 3: jawab dengan intent top1
        # Cek apah intent adalah rekomendasi investasi → penolakan aman
        if intent == "minta_rekomendasi_trading":
            return {
                "jenis": "penolakan_aman",
                "pesan": "Saya tidak bisa memberikan nasihat trading spesifik atau prediksi harga. Namun, saya bisa membantu Anda menganalisis risiko investasi atau menjelaskan tanda bahaya penipuan kripto. Ada topik lain tentang keamanan investasi yang bisa saya jelaskan?",
                "intent": "minta_rekomendasi_trading",  # tetap catat intent terdeteksi
                "skor_top3": skor_top3,
                "jejak_preprocessing": [],
                "sumber": self._ambil_sumber(intent),
            }

        # Jawaban normal
        return {
            "jenis": "jawab",
            "pesan": pesan_dasar
            or self._buat_jawaban(intent)
            or "Maaf, saya belum memiliki respons spesifik untuk kasus ini. Silakan tanyakan tentang topik penipuan kripto.",
            "intent": intent,
            "skor_top3": skor_top3,
            "jejak_preprocessing": [],
            "sumber": self._ambil_sumber(intent),
        }

    def _buat_jawaban(self, intent_id: Optional[str]) -> Optional[str]:
        """Buat respons teks berdasarkan intent yang terdeteksi."""

        if not intent_id:
            return None

        # Ambil intent dari data
        intent_data = None
        if self.intents_data:
            for i in self.intents_data:
                if i["intent_id"] == intent_id:
                    intent_data = i
                    break

        if intent_data and intent_data.get("jawaban"):
            # Ambil jawaban yang randomly dipilih
            jawaban = random.choice(intent_data["jawaban"])
            return jawaban

        # Fallback respons berdasarkan intent
        fallback_responses = {
            "sapaan_bantuan": "Halo! Saya bot penjaga kripto. Ada yang bisa saya bantu tentang keamanan investasi crypto?",
            "rug_pull": "Waspada! Ciri-ciri rug pull antara lain: tim proyek anonim, likuiditas tidak dikunci, dan tidak ada audit tercepat. Saran: lakukan riset mandiri sebelum investasi.",
            "pump_dump": "Waspada! Pergerakan harga yang drastis tanpa alasan fundamentalis sering kali adalah pump & dump. Jangan ikut beli massal berdasarkan sinyal anonim.",
            "phishing_situs_palsu": "Waspada! Jangan pernah memasukkan kredensial atau seed phrase di situs yang dubious. Periksa domain dengan ceklis dan gunakan bookmark halaman resmi.",
            "seed_phrase_keamanan": "Jangan ever memberitahu seed phrase atau private key kepada siapa pun, termasuk bot AI. Ini adalah kunci akses penuh ke dompet kripto Anda.",
            "giveaway_airdrop_palsu": "Waspada! Jika terlalu bagus untuk benar (kirim 0.1 ETH dapat 1 ETH), itu kemungkinan besar scam. Airdrop dan giveaway yang valid tidak meminta transfer dulu.",
            "investasi_bodong": "Waspada! Jaminan profit terus atau return yang pasti dengan modal kecil adalah tanda hallmark penipuan. Semua investasi memiliki risiko.",
            "cek_legalitas_platform": "Saran: Periksa apakah platform memiliki registrasi OJK, whitelist resmi, dan ulasan independen. Jangan hanya bergantung pada iklan social media.",
            "romance_pig_butchering": "Waspada! Jangan pernah investasi bareng orang yang baru Anda kenal di media sosial. Scam romance meminta korban bangun hubungan terlebih dahulu baru meminta modal.",
            "penyamaran_admin_cs": "Jangan pernah transfer uang atau data pribadi berdasarkan permintaan DM/tak didampingi dari 'admin'. Kontak customer service melalui saluran resmi saja.",
            "endorsement_influencer_fomo": "Waspada! Follower atau endorsement influencer tidak menjamin keberhasilan investasi. Lakukan analisis mandiri, jangan dikuti FOMO.",
            "red_flag_umum": "Red flag utama: jaminan profit terus, tidak ada risiko, dan tekanan untuk bertindak segera. Ini standar pola penipuan.",
            "jika_jadi_korban": "Jika Anda sudah jadi korban penipuan, segera: 1) Laporkan ke pihak berwenang, 2) Kontak bank/kartu kredit untuk membatalkan transaksi, 3) Jangan bayar 'fee' untuk pemulihan dana yang belum jelas.",
            "minta_rekomendasi_trading": "Saya tidak bisa memberikan nasihat trading spesifik. Arahkan ke edukasi dan pengecekan legalitas platform sebelum investasi.",
            "red_flag_umum": "Red flag utama: jaminan profit terus, tidak ada risiko, dan tekanan waktu. Ini standar pola penipuan.",
            "jika_jadi_korban": "Jika Anda sudah jadi korban penipuan, segera: 1) Laporkan ke pihak berwenang, 2) Kontak bank/kartu kredit untuk membatalkan transaksi, 3) Jangan bayar 'fee' untuk pemulihan dana yang belum jelas.",
            "ood": "Maaf, kalimat yang Anda tulis terlihat tidak terkait dengan topik kripto/penipuan. Saya dirancang untuk membantu topik terkait keamanan investasi digital.",
        }

        if intent_data and intent_data.get("jawaban"):
            jawaban = random.choice(intent_data["jawaban"])
            return jawaban

        return fallback_responses.get(
            intent_id,
            "Maaf, saya belum memiliki respons spesifik untuk kasus ini. Silakan tanyakan tentang topik penipuan kripto.",
        )

    def _terapkan_kebijakan(
        self,
        intent: Optional[str],
        skor_top3: List[Tuple[str, float]],
        skor: Dict[str, float],
        text_bersih: str,
        pesan_dasar: str,
    ) -> Dict[str, Any]:
        """Terapkan kebijakan ambang (T_HIGH, T_LOW, MARGIN)."""

        if not skor:
            return {
                "jenis": "fallback",
                "pesan": pesan_dasar
                or "Maaf, saya belum mengerti maksud Anda. Bisa Anda jelaskan lebih detail tentang pertanyaan terkait investasi atau keamanan kripto?",
                "intent": None,
                "skor_top3": [],
                "jejak_preprocessing": [],
                "sumber": [],
            }

        skor_top1, skor_1_name = skor_top3[0] if skor_top3 else (0, "")
        skor_top2 = skor_top3[1][1] if len(skor_top3) > 1 else 0

        # Kasus 1: skor terendah dari ambang bawah
        if skor_top1 < self.T_LOW:
            return {
                "jenis": "fallback",
                "pesan": pesan_dasar
                or "Maaf, saya belum mengerti maksud Anda. Bisa Anda jelaskan lebih detail tentang pertanyaan terkait investasi atau keamanan kripto?",
                "intent": None,
                "skor_top3": skor_top3,
                "jejak_preprocessing": [],
                "sumber": self._ambil_sumber(None),
            }

        # Kasus 2: ada gap antara top 1 dan top 2 lebih kecil dari MARGIN → klarifikasi
        if (skor_top1 - skor_top2) < self.MARGIN:
            # Tampilkan 2 pilihan intent teratas
            opsi_1 = skor_1_name or "topik pertama"
            opsi_2 = skor_top3[1][0] if len(skor_top3) > 1 else "topik kedua"

            # pastikan opsi_2 bukan rekomendasi investasi (akan digantikan)
            if opsi_2 == "minta_rekomendasi_trading" and len(skor_top3) > 2:
                opsi_2 = skor_top3[2][0]

            return {
                "jenis": "konteks_lanjutan",
                "pesan": f"Maaf, ada dua topik yang bisa saya bantu: '{opsi_1}' atau '{opsi_2}'. Dari keduanya, yang mana yang Anda maksud?",
                "intent": None,
                "skor_top3": skor_top3,
                "jejak_preprocessing": [],
                "sumber": self._ambil_sumber(None),
            }

        # Kasus 3: jawab dengan intent top1
        # Cek apah intent adalah rekomendasi investasi → penolakan aman
        if intent == "minta_rekomendasi_trading":
            return {
                "jenis": "penolakan_aman",
                "pesan": "Saya tidak bisa memberikan nasihat trading spesifik atau prediksi harga. Namun, saya bisa membantu Anda menganalisis risiko investasi atau menjelaskan tanda bahaya penipuan kripto. Ada topik lain tentang keamanan investasi yang bisa saya jelaskan?",
                "intent": "minta_rekomendasi_trading",
                "skor_top3": skor_top3,
                "jejak_preprocessing": [],
                "sumber": self._ambil_sumber(intent),
            }

        # Jawaban normal
        return {
            "jenis": "jawab",
            "pesan": pesan_dasar
            or self._buat_jawaban(intent)
            or "Maaf, saya belum memiliki respons spesifik untuk kasus ini. Silakan tanyakan tentang topik penipuan kripto.",
            "intent": intent,
            "skor_top3": skor_top3,
            "jejak_preprocessing": [],
            "sumber": self._ambil_sumber(intent),
        }

    # Property untuk mengakses history (baca-only dari luar)
    @property
    def history(self) -> List[Dict[str, Any]]:
        return self._history.copy()


# Contoh penggunaan (bisa dihapus jika tidak diperlukan)
if __name__ == "__main__":
    dm = DialogManager()

    # Test sederhana
    uji = [
        "Hello bot apa kabar?",
        "Apa itu rug pull?",
        "Jangan berikan seed phrase aku!",
        "Profit dijamin terus kan?",
        "Cek legalitas platform dong?",
        "Resep masak ayam goreng",
    ]

    for kalimat in uji:
        hasil = dm.proses(kalimat)
        print(f"Input: {kalimat}")
        print(f"  Jenis: {hasil['jenis']}, Intent: {hasil['intent']}")
        print(f"  Pesan: {hasil['pesan'][:60]}...")
        print()