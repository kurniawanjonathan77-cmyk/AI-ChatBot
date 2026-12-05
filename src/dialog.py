"""dialog.py — Dialog Manager (kebijakan jawab/klarifikasi/fallback & tindak lanjut)."""

from __future__ import annotations

from collections import defaultdict
import json
import re
from typing import Any

from . import DATA_DIR
from .knowledge_base import get_intent, load_intents
from .preprocessing import preprocess
from .safety import check_sensitive
from .tfidf import TfidfBuatan

# Pola eksplisit permintaan saran beli/jual atau prediksi harga
_TRADING_REFUSAL_PATTERNS = [
    re.compile(r"\b(profit|untung|cuan)\s+(dijamin|pasti)\b", re.IGNORECASE),
    re.compile(r"\b(prediksi|ramalan|perkiraan)\s+harga\b", re.IGNORECASE),
    re.compile(r"\b(saran|rekomendasi|rekomen)\s+(beli|jual|koin|coin|token|trading)\b", re.IGNORECASE),
    re.compile(r"\bbeli\s+(atau|ato)\s+jual\b", re.IGNORECASE),
    re.compile(r"\b(akan|bakal|besok|esok|hari ini|minggu ini|bulan depan)\b.*\b(naik|turun)\b", re.IGNORECASE),
    re.compile(r"\b(naik|turun)\b.*\b(besok|esok|hari ini|minggu ini|bulan depan)\b", re.IGNORECASE),
]

_FOLLOWUP_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("contoh", re.compile(r"\b(contoh|kasus|ilustrasi)(nya)?\b", re.IGNORECASE)),
    ("langkah", re.compile(r"\b(langkah|solusi|tindakan|aksi)(nya)?\b", re.IGNORECASE)),
    ("sumber", re.compile(r"\b(sumber|referensi|rujukan)(nya)?\b", re.IGNORECASE)),
    ("tanda_bahaya", re.compile(r"\b(tanda bahaya|red flag|ciri)(nya)?\b", re.IGNORECASE)),
    ("pencegahan", re.compile(r"\b(pencegahan|cegah|antisipasi)(nya)?\b", re.IGNORECASE)),
]

_NEW_TOPIC_TOKENS = {
    "rug",
    "pull",
    "pump",
    "dump",
    "phishing",
    "seed",
    "phrase",
    "private",
    "key",
    "giveaway",
    "airdrop",
    "ponzi",
    "bodong",
    "ojk",
    "bappebti",
    "sipasti",
    "iasc",
    "romance",
    "butchering",
    "influencer",
    "fomo",
    "korban",
    "red",
    "flag",
    "bitcoin",
    "btc",
    "eth",
    "ethereum",
    "prediksi",
    "rekomendasi",
    "trading",
}


def _char_ngrams(tokens: list[str]) -> str:
    """Bangun string token subkata (char_wb 3..5) untuk TfidfBuatan."""
    grams: list[str] = []
    for tok in tokens:
        padded = f"^{tok}$"
        for n in (3, 4, 5):
            if len(padded) >= n:
                for i in range(len(padded) - n + 1):
                    grams.append(f"c{n}_{padded[i : i + n]}")
    return " ".join(grams)


def _word_ngrams(tokens: list[str]) -> str:
    """Bangun string token kata unigram dan bigram untuk TfidfBuatan."""
    feats = list(tokens)
    for i in range(len(tokens) - 1):
        feats.append(f"{tokens[i]}_{tokens[i + 1]}")
    return " ".join(feats)


class DialogManager:
    """Mengelola preprocessing, pencocokan intent TF-IDF, keamanan, dan keputusan dialog."""

    def __init__(
        self,
        t_high: float | None = None,
        t_low: float | None = None,
        margin: float | None = None,
    ) -> None:
        self.t_high = float(t_high) if t_high is not None else 0.24
        self.t_low = float(t_low) if t_low is not None else 0.16
        self.margin = float(margin) if margin is not None else 0.04
        self.last_intent: str | None = None
        self.history: list[dict[str, Any]] = []

        self._intents_data: dict = load_intents() or {"intents": [], "sumber": {}}
        with open(DATA_DIR / "slang_dict.json", "r", encoding="utf-8") as f:
            self._slang_dict: dict[str, str] = json.load(f)
        with open(DATA_DIR / "stopwords_id.txt", "r", encoding="utf-8") as f:
            self._stopwords_set: set[str] = {
                line.strip().lower() for line in f if line.strip()
            }

        self._word_tfidf = TfidfBuatan()
        self._char_tfidf = TfidfBuatan()
        self._centroid_tfidf = TfidfBuatan()
        self._corpus_intent_ids: list[str] = []
        self._centroid_intent_ids: list[str] = []
        self._vocab_words: set[str] = set()

        self._fit_models()

    def _fit_models(self) -> None:
        word_corpus: list[str] = []
        char_corpus: list[str] = []
        centroid_corpus: list[str] = []
        corpus_iids: list[str] = []
        centroid_iids: list[str] = []
        vocab_words: set[str] = set()

        for intent in self._intents_data.get("intents", []):
            iid = intent["intent_id"]
            intent_tokens: list[str] = []

            for kalimat in intent.get("contoh_kalimat", []):
                prep = preprocess(kalimat, self._slang_dict, self._stopwords_set)
                toks = prep["tokens"]
                vocab_words.update(toks)
                intent_tokens.extend(toks)
                word_corpus.append(_word_ngrams(toks))
                char_corpus.append(_char_ngrams(toks))
                corpus_iids.append(iid)

            meta_prep = preprocess(
                f"{intent.get('nama', '')} {intent.get('deskripsi', '')}",
                self._slang_dict,
                self._stopwords_set,
            )
            intent_tokens.extend(meta_prep["tokens"])
            centroid_corpus.append(_word_ngrams(intent_tokens))
            centroid_iids.append(iid)

        self._vocab_words = vocab_words
        self._corpus_intent_ids = corpus_iids
        self._centroid_intent_ids = centroid_iids

        if word_corpus:
            self._word_tfidf.fit(word_corpus)
            self._char_tfidf.fit(char_corpus)
        if centroid_corpus:
            self._centroid_tfidf.fit(centroid_corpus)

    def reset(self) -> None:
        """Bersihkan konteks topik aktif dan riwayat sesi."""
        self.last_intent = None
        self.history.clear()

    def set_thresholds(self, t_high: float, t_low: float, margin: float) -> None:
        """Perbarui ambang keputusan dialog secara dinamis."""
        t_high_f = float(t_high)
        t_low_f = float(t_low)
        margin_f = float(margin)
        if not (0.0 <= t_low_f <= t_high_f <= 1.0):
            raise ValueError("Harus memenuhi 0 <= T_LOW <= T_HIGH <= 1.")
        if not (0.0 <= margin_f <= 1.0):
            raise ValueError("MARGIN harus di antara 0 dan 1.")
        self.t_high = t_high_f
        self.t_low = t_low_f
        self.margin = margin_f

    def _load_intents(self) -> dict:
        return self._intents_data

    def _resolve_sources(self, source_ids: list[str]) -> list[dict[str, str]]:
        sources_map = self._intents_data.get("sumber", {})
        resolved: list[dict[str, str]] = []
        default_date = self._intents_data.get("tanggal_akses_sumber", "")
        for sid in source_ids:
            src = sources_map.get(sid)
            if src:
                resolved.append(
                    {
                        "id": sid,
                        "judul": src.get("judul", sid),
                        "url": src.get("url", ""),
                        "tanggal_akses": src.get("tanggal_akses", default_date),
                    }
                )
        return resolved

    def _hitung_skor(self, tokens: list[str]) -> dict[str, float]:
        if not self._corpus_intent_ids or not tokens:
            return {}

        word_sims = self._word_tfidf.transform(_word_ngrams(tokens), include_oov_norm=True)
        char_sims = self._char_tfidf.transform(_char_ngrams(tokens), include_oov_norm=True)
        cent_sims = self._centroid_tfidf.transform(_word_ngrams(tokens), include_oov_norm=True)

        grouped: dict[str, list[float]] = defaultdict(list)
        for idx, iid in enumerate(self._corpus_intent_ids):
            combined_ex = 0.70 * word_sims[idx] + 0.30 * char_sims[idx]
            grouped[iid].append(max(0.0, combined_ex))

        cent_map = {
            iid: max(0.0, cent_sims[idx])
            for idx, iid in enumerate(self._centroid_intent_ids)
        }

        skor: dict[str, float] = {}
        for iid, ex_list in grouped.items():
            ex_sorted = sorted(ex_list, reverse=True)
            max_ex = ex_sorted[0]
            top2_avg = sum(ex_sorted[:2]) / len(ex_sorted[:2])
            blended_ex = 0.70 * max_ex + 0.30 * top2_avg
            final = 0.75 * blended_ex + 0.25 * cent_map.get(iid, 0.0)
            skor[iid] = round(min(1.0, max(0.0, final)), 4)
        return skor

    def _detect_followup(self, pesan: str, explicit_slot: str | None = None) -> str | None:
        if explicit_slot in {"contoh", "langkah", "sumber", "tanda_bahaya", "pencegahan"}:
            return explicit_slot
        if not self.last_intent:
            return None
        lower = pesan.strip().lower()
        explicit_map = {
            "minta_contoh": "contoh",
            "minta_langkah": "langkah",
            "minta_sumber": "sumber",
            "minta_tanda_bahaya": "tanda_bahaya",
            "minta_pencegahan": "pencegahan",
        }
        if lower in explicit_map:
            return explicit_map[lower]

        toks = re.findall(r"[a-z0-9]+", lower)
        if 0 < len(toks) <= 5 and not (set(toks) & _NEW_TOPIC_TOKENS):
            for slot, pat in _FOLLOWUP_PATTERNS:
                if pat.search(lower):
                    return slot
        return None

    def _build_answer_response(
        self,
        intent_obj: dict,
        jenis: str,
        skor_top3: list[tuple[str, float]],
        jejak: dict,
    ) -> dict[str, Any]:
        iid = intent_obj["intent_id"]
        jawaban = intent_obj.get("jawaban", {})
        resolved_sources = self._resolve_sources(jawaban.get("sumber", []))
        self.last_intent = iid

        tindak_lanjut = []
        for target_id in intent_obj.get("tindak_lanjut", []):
            target_obj = get_intent(target_id, self._intents_data)
            if target_obj:
                tindak_lanjut.append({"intent_id": target_id, "nama": target_obj["nama"]})

        return {
            "jenis": jenis,
            "pesan": jawaban.get("ringkasan", ""),
            "intent": iid,
            "intent_nama": intent_obj.get("nama", iid),
            "skor_top3": skor_top3,
            "jejak_preprocessing": jejak,
            "jejak": jejak,
            "teks_jawaban": jawaban.get("penjelasan", ""),
            "penjelasan": jawaban.get("penjelasan", ""),
            "tanda_bahaya": list(jawaban.get("tanda_bahaya", [])),
            "pencegahan": list(jawaban.get("pencegahan", [])),
            "contoh_kasus_generik": jawaban.get("contoh_kasus_generik", ""),
            "langkah": list(jawaban.get("langkah", [])),
            "tindak_lanjut": tindak_lanjut,
            "sumber": resolved_sources,
        }

    def proses(
        self,
        pesan: str,
        data: dict | None = None,
        selected_intent: str | None = None,
        followup_slot: str | None = None,
    ) -> dict[str, Any]:
        """Proses pesan pengguna dan hasilkan keputusan dialog lengkap."""
        if data is not None:
            self._intents_data = data

        # 1. Validasi
        if not pesan or not str(pesan).strip():
            return {
                "jenis": "error_validasi",
                "pesan": "Teks tidak boleh kosong.",
                "intent": None,
                "skor_top3": [],
                "jejak_preprocessing": {},
                "jejak": {},
                "teks_jawaban": "",
                "sumber": [],
            }
        if len(pesan) > 1000:
            return {
                "jenis": "error_validasi",
                "pesan": "Pesan terlalu panjang (maksimal 1000 karakter).",
                "intent": None,
                "skor_top3": [],
                "jejak_preprocessing": {},
                "jejak": {},
                "teks_jawaban": "",
                "sumber": [],
            }

        # 2. Safety check (deteksi & masking data sensitif)
        sens, tipe, masked = check_sensitive(pesan)
        if sens:
            return {
                "jenis": "peringatan_sensitif",
                "pesan": (
                    f"Terdeteksi data sensitif ({tipe}). Jangan pernah membagikan seed phrase, "
                    f"private key, password, atau kode OTP kepada siapa pun termasuk bot ini. "
                    f"Segera hapus pesan Anda. Teks tersensor: {masked}"
                ),
                "intent": None,
                "skor_top3": [],
                "jejak_preprocessing": {"awal": "[DISENSOR]"},
                "jejak": {"awal": "[DISENSOR]"},
                "teks_jawaban": "",
                "sumber": self._resolve_sources(["S1", "S4"]),
            }

        # 3. Preprocessing lengkap
        prep = preprocess(
            pesan,
            self._slang_dict,
            self._stopwords_set,
            vocab=self._vocab_words,
            use_typo_correction=True,
        )
        jejak = {
            "awal": prep["awal"],
            "setelah_lower": prep["setelah_3"],
            "setelah_typo": prep["setelah_5"],
            "setelah_stop": prep["setelah_6"],
            "setelah_stem": prep["setelah_7"],
            "tokens": prep["tokens"],
        }

        # 4. Pemilihan intent langsung (klik opsi klarifikasi / daftar topik)
        if selected_intent:
            chosen = get_intent(selected_intent, self._intents_data)
            if chosen:
                resp = self._build_answer_response(chosen, "jawab", [(selected_intent, 1.0)], jejak)
                self.history.append({"pesan": pesan, "jenis": resp["jenis"], "intent": selected_intent})
                return resp

        # 5. Cek tindak lanjut dari topik sebelumnya
        slot = self._detect_followup(pesan, explicit_slot=followup_slot)
        if slot and self.last_intent:
            last_obj = get_intent(self.last_intent, self._intents_data)
            if last_obj:
                jaw = last_obj.get("jawaban", {})
                if slot == "contoh":
                    isi = jaw.get("contoh_kasus_generik", "Contoh kasus tidak tersedia.")
                    msg = f"Contoh kasus ({last_obj['nama']}): {isi}"
                elif slot == "langkah":
                    items = jaw.get("langkah", [])
                    msg = f"Langkah praktis ({last_obj['nama']}):\n" + "\n".join(
                        f"{i}. {it}" for i, it in enumerate(items, 1)
                    )
                elif slot == "tanda_bahaya":
                    items = jaw.get("tanda_bahaya", [])
                    msg = (
                        f"Tanda bahaya ({last_obj['nama']}):\n" + "\n".join(f"- {it}" for it in items)
                        if items
                        else f"Tidak ada daftar tanda bahaya khusus untuk {last_obj['nama']}."
                    )
                elif slot == "pencegahan":
                    items = jaw.get("pencegahan", [])
                    msg = f"Pencegahan ({last_obj['nama']}):\n" + "\n".join(f"- {it}" for it in items)
                else:  # sumber
                    srcs = self._resolve_sources(jaw.get("sumber", []))
                    msg = f"Sumber resmi ({last_obj['nama']}): " + "; ".join(
                        f"[{s['id']}] {s['judul']}" for s in srcs
                    )
                    return {
                        "jenis": "konteks_lanjutan",
                        "pesan": msg,
                        "intent": self.last_intent,
                        "intent_nama": last_obj["nama"],
                        "skor_top3": [(self.last_intent, 1.0)],
                        "jejak_preprocessing": jejak,
                        "jejak": jejak,
                        "teks_jawaban": msg,
                        "sumber": srcs,
                    }

                return {
                    "jenis": "konteks_lanjutan",
                    "pesan": msg,
                    "intent": self.last_intent,
                    "intent_nama": last_obj["nama"],
                    "skor_top3": [(self.last_intent, 1.0)],
                    "jejak_preprocessing": jejak,
                    "jejak": jejak,
                    "teks_jawaban": msg,
                    "sumber": self._resolve_sources(jaw.get("sumber", [])),
                }

        # 6. Penolakan aman eksplisit untuk permintaan prediksi/rekomendasi trading
        lower_norm = prep["setelah_3"].lower()
        if any(p.search(lower_norm) for p in _TRADING_REFUSAL_PATTERNS):
            ref_obj = get_intent("minta_rekomendasi_trading", self._intents_data)
            if ref_obj:
                resp = self._build_answer_response(
                    ref_obj, "penolakan_aman", [("minta_rekomendasi_trading", 1.0)], jejak
                )
                self.history.append({"pesan": pesan, "jenis": resp["jenis"], "intent": resp["intent"]})
                return resp

        # 7. Hitung skor TF-IDF terhadap semua intent
        skor_per_intent = self._hitung_skor(prep["tokens"])
        skor_terurut = sorted(skor_per_intent.items(), key=lambda x: x[1], reverse=True)
        top1_id, top1_skor = skor_terurut[0] if skor_terurut else (None, 0.0)
        top2_skor = skor_terurut[1][1] if len(skor_terurut) > 1 else 0.0

        # 8. Keputusan berdasarkan ambang T_LOW, T_HIGH, MARGIN
        if top1_skor < self.t_low or not top1_id:
            daftar = [i["nama"] for i in self._intents_data.get("intents", [])]
            return {
                "jenis": "fallback",
                "pesan": (
                    "Maaf, saya belum mengenali maksud pertanyaan Anda atau pertanyaan berada di luar "
                    "topik edukasi anti-penipuan kripto. Topik yang tersedia: " + ", ".join(daftar)
                ),
                "intent": None,
                "skor_top3": skor_terurut[:3],
                "jejak_preprocessing": jejak,
                "jejak": jejak,
                "teks_jawaban": "",
                "sumber": self._resolve_sources(["S7", "S8", "S9"]),
            }

        if top1_skor < self.t_high or (top1_skor - top2_skor) < self.margin:
            pilihan = skor_terurut[:2]
            pilihan_obj = []
            for cid, cscore in pilihan:
                cobj = get_intent(cid, self._intents_data)
                if cobj:
                    pilihan_obj.append({"intent_id": cid, "nama": cobj["nama"], "skor": cscore})
            daftar_text = "\n".join(
                f"{idx}. {p['nama']} (skor {p['skor']:.3f})" for idx, p in enumerate(pilihan_obj, 1)
            )
            return {
                "jenis": "klarifikasi",
                "pesan": "Saya mendeteksi beberapa kemungkinan topik yang mirip:\n" + daftar_text + "\n\nPilih topik yang Anda maksud:",
                "intent": None,
                "pilihan_klarifikasi": pilihan_obj,
                "skor_top3": skor_terurut[:3],
                "jejak_preprocessing": jejak,
                "jejak": jejak,
                "teks_jawaban": "",
                "sumber": [],
            }

        # 9. Jawab langsung top-1
        top_intent = get_intent(top1_id, self._intents_data)
        if not top_intent:
            return {
                "jenis": "fallback",
                "pesan": "Kesalahan pengenalan intent.",
                "intent": None,
                "skor_top3": skor_terurut[:3],
                "jejak_preprocessing": jejak,
                "jejak": jejak,
                "teks_jawaban": "",
                "sumber": [],
            }

        jenis_final = "penolakan_aman" if top1_id == "minta_rekomendasi_trading" else "jawab"
        resp = self._build_answer_response(top_intent, jenis_final, skor_terurut[:3], jejak)
        self.history.append({"pesan": pesan, "jenis": resp["jenis"], "intent": top1_id})
        return resp
