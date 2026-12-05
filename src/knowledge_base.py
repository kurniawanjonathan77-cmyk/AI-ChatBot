"""knowledge_base.py — Load dan validasi knowledge base (data/intents.json)."""

from __future__ import annotations

import json
import pathlib
import re
from typing import Any, Dict, List, Optional

DATA_DIR = pathlib.Path(__file__).resolve().parent.parent / "data"
INTENTS_FILE = DATA_DIR / "intents.json"

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def _load_intents(path: pathlib.Path = INTENTS_FILE) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _validate_intents(data: dict) -> Optional[dict]:
    """Validasi skema, jumlah contoh, panjang penjelasan, dan integritas sumber."""
    try:
        versi = data.get("versi")
        if versi != "1.0":
            return None

        intents: List[dict] = data.get("intents", [])
        if len(intents) < 10:
            return None

        sumber_top_level: Dict[str, Any] = data.get("sumber", {})
        for key in ("S1", "S2", "S3", "S4", "S5", "S6"):
            if key not in sumber_top_level:
                return None

        all_claims: set[str] = set()
        intent_ids: set[str] = set()

        for intent in intents:
            iid = intent.get("intent_id")
            nama = intent.get("nama")
            deskripsi = intent.get("deskripsi")
            if not iid or not nama or not deskripsi:
                return None
            if iid in intent_ids:
                return None
            intent_ids.add(iid)

            contoh: List[str] = intent.get("contoh_kalimat", [])
            if len(contoh) < 8:
                return None
            for c in contoh:
                kalimat = str(c).strip()
                if not kalimat:
                    return None
                norm = kalimat.lower()
                if norm in all_claims:
                    return None
                all_claims.add(norm)

            jawaban = intent.get("jawaban", {})
            ringkasan = str(jawaban.get("ringkasan", "")).strip()
            if not ringkasan:
                return None
            kalimat_ringkasan = [s for s in _SENTENCE_SPLIT_RE.split(ringkasan) if s.strip()]
            if len(kalimat_ringkasan) > 2:
                return None

            kata_penjelasan = len(str(jawaban.get("penjelasan", "")).split())
            if kata_penjelasan < 80 or kata_penjelasan > 150:
                return None

            sumber_jawaban: List[str] = jawaban.get("sumber", [])
            if not sumber_jawaban:
                return None
            for s in sumber_jawaban:
                if s not in sumber_top_level:
                    return None

        for intent in intents:
            for target in intent.get("tindak_lanjut", []):
                if target not in intent_ids:
                    return None

        return data
    except Exception:
        return None


def load_intents(path: pathlib.Path = INTENTS_FILE) -> Optional[dict]:
    """Muat dan validasi berkas intents.json."""
    data = _load_intents(path)
    return _validate_intents(data)


def get_intent(intent_id: str, data: dict) -> Optional[dict]:
    """Ambil objek intent berdasarkan intent_id."""
    for intent in data.get("intents", []):
        if intent.get("intent_id") == intent_id:
            return intent
    return None


def list_intent_ids(data: dict) -> List[str]:
    """Kembalikan daftar seluruh intent_id dalam knowledge base."""
    return [i.get("intent_id") for i in data.get("intents", []) if i.get("intent_id")]
