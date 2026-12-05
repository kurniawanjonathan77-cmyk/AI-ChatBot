#!/usr/bin/env python3
"""Aplikasi Chatbot Anti-Penipuan Kripto — Backend stdlib HTTP Server.

Menjalankan server lokal yang melayani:
- /            -> halaman utama (index.html)
- /style.css   -> stylesheet
- /script.js   -> logika interaktivitas
- /api/chat    -> percakapan chatbot & tindak lanjut multi-giliran
- /api/analyze -> analisis risiko red-flag & deteksi data sensitif
- /api/config  -> membaca/mengubah ambang T_HIGH, T_LOW, MARGIN
- /api/reset   -> membersihkan konteks sesi
- /api/intents -> daftar topik edukasi
- /api/evaluate-> pengujian pada data/dev_set.csv
"""

from __future__ import annotations

import argparse
import csv
from http import HTTPStatus
import http.server
import json
import pathlib
import sys
import threading
import urllib.parse
import webbrowser

from src.dialog import DialogManager
from src.safety import analyze_message_risk

# --- Konfigurasi ---
PORT = 8080
PROJECT_ROOT = pathlib.Path(__file__).resolve().parent  # .../Kecerdasan_Buatan
HTML_FILE = PROJECT_ROOT / "index.html"
CSS_FILE = PROJECT_ROOT / "style.css"
JS_FILE = PROJECT_ROOT / "script.js"
DEV_SET_FILE = PROJECT_ROOT / "data" / "dev_set.csv"


class ChatbotServer(http.server.ThreadingHTTPServer):
    """ThreadingHTTPServer yang menyimpan sesi DialogManager secara thread-safe."""

    allow_reuse_address = True

    def __init__(self, server_address: tuple[str, int]) -> None:
        self._lock = threading.RLock()
        self._sessions: dict[str, DialogManager] = {}
        # Instance template untuk membaca daftar topik & evaluasi tanpa mengganggu sesi chat.
        self._base_dm = DialogManager()
        super().__init__(server_address, ChatbotHandler)

    def get_session_dm(self, session_id: str | None) -> tuple[str, DialogManager]:
        sid = session_id or "default"
        with self._lock:
            if sid not in self._sessions:
                self._sessions[sid] = DialogManager(
                    t_high=self._base_dm.t_high,
                    t_low=self._base_dm.t_low,
                    margin=self._base_dm.margin,
                )
            return sid, self._sessions[sid]

    def reset_session(self, session_id: str | None) -> str:
        sid, dm = self.get_session_dm(session_id)
        with self._lock:
            dm.reset()
        return sid

    def evaluate_dev_set(self, t_high: float, t_low: float, margin: float) -> dict:
        """Evaluasi akurasi DialogManager pada data/dev_set.csv."""
        if not DEV_SET_FILE.exists():
            return {"error": "Berkas data/dev_set.csv tidak ditemukan."}

        dm = DialogManager(t_high=t_high, t_low=t_low, margin=margin)
        with open(DEV_SET_FILE, "r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))

        in_ok = in_tot = 0
        ood_ok = ood_tot = 0
        amb_ok = amb_tot = 0
        details = []

        for row in rows:
            dm.reset()
            res = dm.proses(row["kalimat"])
            kat = row["kategori"]
            pred_top = res["intent"] or (res["skor_top3"][0][0] if res["skor_top3"] else None)
            top_score = res["skor_top3"][0][1] if res["skor_top3"] else 0.0

            if kat == "ood":
                ood_tot += 1
                passed = res["jenis"] == "fallback"
                ood_ok += int(passed)
            elif kat == "ambigu":
                amb_tot += 1
                acceptable = {x.strip() for x in row["intent_dapat_diterima"].split("|") if x.strip()}
                cand_set = (
                    {res["intent"]}
                    if res["intent"]
                    else {c["intent_id"] for c in res.get("pilihan_klarifikasi", [])}
                )
                passed = bool(cand_set & acceptable)
                amb_ok += int(passed)
            else:
                in_tot += 1
                passed = pred_top == row["intent_benar"]
                in_ok += int(passed)

            details.append(
                {
                    "kalimat": row["kalimat"],
                    "kategori": kat,
                    "intent_benar": row["intent_benar"],
                    "prediksi": pred_top or "(fallback)",
                    "jenis_keputusan": res["jenis"],
                    "skor": round(float(top_score), 4),
                    "lulus": passed,
                }
            )

        return {
            "total": len(rows),
            "in_domain": {"benar": in_ok, "total": in_tot, "akurasi": round(in_ok / in_tot if in_tot else 0.0, 4)},
            "ood": {"benar": ood_ok, "total": ood_tot, "akurasi": round(ood_ok / ood_tot if ood_tot else 0.0, 4)},
            "ambigu": {"benar": amb_ok, "total": amb_tot, "akurasi": round(amb_ok / amb_tot if amb_tot else 0.0, 4)},
            "thresholds": {"t_high": t_high, "t_low": t_low, "margin": margin},
            "details": details,
        }


class ChatbotHandler(http.server.BaseHTTPRequestHandler):
    """Handler HTTP untuk file statis HTML/CSS/JS dan endpoint API Python."""

    server: ChatbotServer  # type: ignore[assignment]

    def log_message(self, format: str, *args) -> None:
        pass

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path: pathlib.Path, mime_type: str) -> None:
        try:
            content = path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", f"{mime_type}; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        except FileNotFoundError:
            self.send_response(HTTPStatus.NOT_FOUND)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"File not found")

    def _read_json_body(self) -> dict:
        raw_len = self.headers.get("Content-Length", "0")
        try:
            content_length = int(raw_len)
        except ValueError as exc:
            raise ValueError("Content-Length tidak valid.") from exc
        if content_length <= 0:
            return {}
        body = self.rfile.read(content_length)
        try:
            parsed = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Body JSON tidak valid.") from exc
        if not isinstance(parsed, dict):
            raise ValueError("Payload JSON harus berupa objek.")
        return parsed

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            self._send_file(HTML_FILE, "text/html")
        elif path == "/style.css":
            self._send_file(CSS_FILE, "text/css")
        elif path == "/script.js":
            self._send_file(JS_FILE, "application/javascript")
        elif path == "/favicon.ico":
            self.send_response(HTTPStatus.NO_CONTENT)
            self.end_headers()
        elif path == "/api/health":
            intents = self.server._base_dm._intents_data.get("intents", [])
            self._send_json(HTTPStatus.OK, {"status": "ok", "intents_count": len(intents)})
        elif path == "/api/intents":
            intents = self.server._base_dm._intents_data.get("intents", [])
            topics = [
                {
                    "intent_id": it["intent_id"],
                    "nama": it["nama"],
                    "deskripsi": it["deskripsi"],
                }
                for it in intents
            ]
            self._send_json(HTTPStatus.OK, {"topics": topics})
        elif path == "/api/config":
            sid = query.get("session_id", ["default"])[0]
            _, dm = self.server.get_session_dm(sid)
            self._send_json(
                HTTPStatus.OK,
                {"t_high": dm.t_high, "t_low": dm.t_low, "margin": dm.margin},
            )
        elif path == "/api/evaluate":
            sid = query.get("session_id", ["default"])[0]
            _, dm = self.server.get_session_dm(sid)
            report = self.server.evaluate_dev_set(dm.t_high, dm.t_low, dm.margin)
            self._send_json(HTTPStatus.OK, report)
        else:
            self.send_response(HTTPStatus.NOT_FOUND)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"404 Not Found")

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        try:
            data = self._read_json_body()
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"jenis": "error", "pesan": str(exc)})
            return

        if path == "/api/chat":
            user_text = str(data.get("pesan", ""))
            session_id = data.get("session_id")
            selected_intent = data.get("selected_intent")
            followup_slot = data.get("followup_slot")

            sid, dm = self.server.get_session_dm(str(session_id) if session_id else None)
            try:
                result = dm.proses(
                    user_text,
                    selected_intent=str(selected_intent) if selected_intent else None,
                    followup_slot=str(followup_slot) if followup_slot else None,
                )
                result["session_id"] = sid
                result["thresholds"] = {"t_high": dm.t_high, "t_low": dm.t_low, "margin": dm.margin}
                self._send_json(HTTPStatus.OK, result)
            except Exception as exc:
                self._send_json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {
                        "jenis": "error",
                        "pesan": f"Error server: {exc}",
                        "intent": None,
                        "skor_top3": [],
                        "jejak_preprocessing": {},
                        "sumber": [],
                    },
                )
            return

        if path == "/api/reset":
            sid = self.server.reset_session(data.get("session_id"))
            self._send_json(HTTPStatus.OK, {"status": "reset", "session_id": sid})
            return

        if path == "/api/config":
            session_id = data.get("session_id")
            _, dm = self.server.get_session_dm(str(session_id) if session_id else None)
            try:
                t_high = float(data["t_high"])
                t_low = float(data["t_low"])
                margin = float(data["margin"])
                dm.set_thresholds(t_high, t_low, margin)
            except (KeyError, TypeError, ValueError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return
            self._send_json(
                HTTPStatus.OK,
                {"t_high": dm.t_high, "t_low": dm.t_low, "margin": dm.margin},
            )
            return

        if path == "/api/analyze":
            pesan = str(data.get("pesan", ""))
            risk = analyze_message_risk(pesan)
            # Gunakan instance DM terpisah agar analisis kalimat tidak mengotori konteks percakapan.
            preview_dm = DialogManager(
                t_high=self.server._base_dm.t_high,
                t_low=self.server._base_dm.t_low,
                margin=self.server._base_dm.margin,
            )
            cls_res = preview_dm.proses(pesan) if pesan.strip() else {"skor_top3": [], "jejak_preprocessing": {}}
            risk["skor_top3"] = cls_res.get("skor_top3", [])
            risk["jejak_preprocessing"] = cls_res.get("jejak_preprocessing", {})
            risk["jenis_intent"] = cls_res.get("jenis")
            risk["intent_terdekat"] = cls_res.get("intent_nama") or cls_res.get("intent")
            self._send_json(HTTPStatus.OK, risk)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint tidak ditemukan."})


def create_server(host: str = "127.0.0.1", port: int = PORT) -> ChatbotServer:
    """Buat instance server siap pakai (port=0 untuk port acak saat pengujian)."""
    return ChatbotServer((host, port))


def run_server(host: str = "127.0.0.1", port: int = PORT, open_browser: bool = True) -> None:
    """Jalankan server lokal dan buka browser jika diminta."""
    try:
        httpd = create_server(host=host, port=port)
    except OSError as exc:
        print(f"✗ Tidak dapat menjalankan server di port {port}: {exc}")
        print(f"  Pastikan port {port} tidak digunakan oleh proses lain.")
        sys.exit(1)

    actual_port = httpd.server_port
    print("\n=== Server AI Chatbot berjalan ===")
    print(f"Akses dari browser: http://{host}:{actual_port}")
    print(f"Root: {PROJECT_ROOT}")
    print("---")
    print("Keterangan:")
    print("  • Ketik pesan di kolom input dan kirim (atau tekan Enter)")
    print("  • Gunakan tombol Reset untuk membersihkan riwayat sesi")
    print("  • Panel 'Mengapa bot menjawab begini?' menampilkan jejak preprocessing & skor")
    print("  • Tab Analisis untuk risk scoring kalimat penawaran")
    print("  • Tab Pengujian untuk evaluasi langsung pada data/dev_set.csv")
    print("---")
    print("Tekan Ctrl+C untuk berhenti\n")

    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(f"http://{host}:{actual_port}")).start()

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nServer dihentikan.")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Server AI Chatbot Anti-Penipuan Kripto")
    parser.add_argument("--host", default="127.0.0.1", help="Host binding (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=PORT, help=f"Port server (default: {PORT})")
    parser.add_argument("--no-browser", action="store_true", help="Jangan buka browser otomatis")
    args = parser.parse_args()

    print("Memulai server AI Chatbot Anti-Penipuan Kripto...")
    run_server(host=args.host, port=args.port, open_browser=not args.no_browser)
