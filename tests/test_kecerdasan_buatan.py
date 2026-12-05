"""Pengujian menyeluruh untuk proyek Kecerdasan_Buatan."""

from __future__ import annotations

import csv
import json
import pathlib
import threading
import urllib.error
import urllib.request

from app import create_server
from src.dialog import DialogManager
from src.knowledge_base import load_intents
from src.preprocessing import preprocess
from src.safety import analyze_message_risk, check_sensitive
from src.tfidf import compare_with_sklearn

BASE_DIR = pathlib.Path(__file__).resolve().parent.parent
_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _http_json(url: str, method: str = "GET", payload: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with _NO_PROXY.open(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def test_knowledge_base_and_tfidf_parity() -> None:
    data = load_intents()
    assert data is not None
    assert len(data["intents"]) == 14
    diff = compare_with_sklearn(
        [
            "rug pull likuiditas tidak dikunci",
            "pump and dump grup sinyal telegram",
            "cek legalitas platform ojk sipasti",
        ]
    )
    assert diff < 1e-12


def test_preprocessing_and_safety() -> None:
    slang = json.loads((BASE_DIR / "data" / "slang_dict.json").read_text(encoding="utf-8"))
    stops = {
        ln.strip().lower()
        for ln in (BASE_DIR / "data" / "stopwords_id.txt").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    res = preprocess("Cek legalitasnya gak usah bljr? yg aman!", slang, stops)
    assert "tidak" in res["tokens"]
    assert "belajar" in res["tokens"]
    assert "yang" not in res["tokens"]

    assert check_sensitive("Apa itu seed phrase?")[0] is False
    assert check_sensitive("OTP saya 482910")[0] is True
    assert check_sensitive("a" * 64)[0] is True
    assert check_sensitive("alpha bravo charlie delta echo foxtrot golf hotel india juliet kilo lima")[0] is True

    risk = analyze_message_risk("Profit 5% tiap minggu dijamin aman, transfer ke rekening pribadi!")
    assert risk["tingkat"] == "TINGGI"
    assert risk["skor_risiko"] >= 55


def test_dialog_manager_and_dev_set() -> None:
    dm = DialogManager()
    with open(BASE_DIR / "data" / "dev_set.csv", "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    in_ok = in_tot = ood_ok = ood_tot = 0
    for row in rows:
        dm.reset()
        res = dm.proses(row["kalimat"])
        if row["kategori"] == "ood":
            ood_tot += 1
            ood_ok += int(res["jenis"] == "fallback")
        elif row["kategori"] != "ambigu":
            in_tot += 1
            pred = res["intent"] or (res["skor_top3"][0][0] if res["skor_top3"] else None)
            in_ok += int(pred == row["intent_benar"])

    assert in_ok / in_tot >= 0.95
    assert ood_ok / ood_tot == 1.0

    # Uji multi-giliran + penolakan aman
    dm.reset()
    r1 = dm.proses("Apa itu rug pull?")
    assert r1["jenis"] == "jawab"
    assert r1["intent"] == "rug_pull"
    r2 = dm.proses("contohnya gimana?")
    assert r2["jenis"] == "konteks_lanjutan"
    r3 = dm.proses("Akan naik ga Bitcoin besok?")
    assert r3["jenis"] == "penolakan_aman"


def test_app_server_end_to_end() -> None:
    srv = create_server(host="127.0.0.1", port=0)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{srv.server_port}"

    try:
        for path, marker in [
            ("/", "AI Anti-Penipuan Kripto"),
            ("/style.css", "box-sizing: border-box"),
            ("/script.js", "/api/chat"),
        ]:
            with _NO_PROXY.open(f"{base}{path}", timeout=5) as resp:
                assert resp.status == 200
                assert marker in resp.read().decode("utf-8")

        st, health = _http_json(f"{base}/api/health")
        assert st == 200 and health["intents_count"] == 14

        st, c1 = _http_json(f"{base}/api/chat", "POST", {"pesan": "Apa itu rug pull?", "session_id": "e2e"})
        assert st == 200 and c1["jenis"] == "jawab" and c1["intent"] == "rug_pull"

        st, c2 = _http_json(
            f"{base}/api/chat",
            "POST",
            {"pesan": "minta_langkah", "session_id": "e2e", "followup_slot": "langkah"},
        )
        assert st == 200 and c2["jenis"] == "konteks_lanjutan"

        st, an = _http_json(
            f"{base}/api/analyze",
            "POST",
            {"pesan": "Profit tetap dijamin tanpa risiko transfer ke rekening pribadi"},
        )
        assert st == 200 and an["tingkat"] == "TINGGI"

        st, ev = _http_json(f"{base}/api/evaluate?session_id=e2e")
        assert st == 200 and ev["in_domain"]["akurasi"] >= 0.95 and ev["ood"]["akurasi"] == 1.0

        st, bad_cfg = _http_json(
            f"{base}/api/config",
            "POST",
            {"session_id": "e2e", "t_high": 0.2, "t_low": 0.6, "margin": 0.1},
        )
        assert st == 400 and "error" in bad_cfg
    finally:
        srv.shutdown()
        srv.server_close()
        thread.join(timeout=3)
