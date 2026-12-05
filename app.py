#!/usr/bin/env python3
"""Aplikasi Chatbot Anti-Penipuan Kripto — Backend stdlib HTTP Server.

Menjalankan server lokal yang melayani:
- /          → halaman utama (index.html)
- /style.css → stylesheet
- /script.js → logika interaktivitas
- /favicon.ico (opsional)

Tidak butuh dependensi luar (hanya Python standar).
Akses dari browser: http://localhost:8080

Catatan: Ini deviasi dari brief yang mewajibkan Streamlit,
tapi sesuai pilihan arsitektur HTML/CSS/JS + backend Python
yang disepakati bersama. Deviasi dicatat di README.
"""

import http.server
import socketserver
import os
import pathlib
import threading
import webbrowser
import sys
import json
import urllib.parse

# --- Konfigurasi ---
PORT = 8008
PROJECT_ROOT = pathlib.Path(__file__).parent  # .../Kecerdanaan_Buatan
HTML_FILE = PROJECT_ROOT / "index.html"
CSS_FILE = PROJECT_ROOT / "style.css"
JS_FILE = PROJECT_ROOT / "script.js"

# --- Handler request ---
class ChatbotHandler(http.server.BaseHTTPRequestHandler):
    # Suppress default logging for cleaner output
    def log_message(self, format, *args):
        pass  # Hapus komentar ini kalau mau lihat log akses

    def do_GET(self):
        parsed_path = urllib.parse.urlparse(self.path)

        if parsed_path.path == "/" or parsed_path.path == "/index.html":
            self._send_file(HTML_FILE, "text/html")
        elif parsed_path.path == "/style.css":
            self._send_file(CSS_FILE, "text/css")
        elif parsed_path.path == "/script.js":
            self._send_file(JS_FILE, "application/javascript")
        elif parsed_path.path == "/favicon.ico":
            self.send_response(404)
            self.end_headers()
        else:
            self.send_response(404)
            self.send_header("Content-type", "text/plain")
            self.end_headers()
            self.wfile.write(b"404 Not Found")

    def do_POST(self):
        parsed_path = urllib.parse.urlparse(self.path)
        if parsed_path.path == "/api/chat":
            # Baca body JSON
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length) if content_length else b"{}"
            try:
                data = json.loads(body.decode("utf-8")) if body else {}
            except json.JSONDecodeError:
                data = {}

            user_text = data.get("pesan", "")
            # Proses melalui dialog manager
            try:
                from src.dialog import DialogManager
                dm = DialogManager()
                result = dm.proses(user_text, None)  # data KB diinternal
                # response sesuai format yang diharapkan frontend
                response = {
                    "jenis": result.get("jenis", "error"),
                    "pesan": result.get("pesan", "Error proses"),
                    "intent": result.get("intent"),
                    "skor_top3": result.get("skor_top3", []),
                    "jejak": result.get("jejak_preprocessing", []),
                    "sumber": result.get("sumber", []),
                }
            except Exception as e:
                response = {
                    "jenis": "error",
                    "pesan": f"Error server: {str(e)}",
                    "intent": None,
                    "skor_top3": [],
                    "jejak": [],
                    "sumber": [],
                }

            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(response, ensure_ascii=False).encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()

    def _send_file(self, path, mime_type):
        try:
            with open(path, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-type", mime_type)
            self.end_headers()
            self.wfile.write(content)
        except FileNotFoundError:
            self.send_response(404)
            self.send_header("Content-type", "text/plain")
            self.end_headers()
            self.wfile.write(b"File not found")


# --- Fungsi utama ---
def run_server(port=PORT, open_browser=True):
    """Start HTTP server di port yang ditentukan."""
    try:
        with socketserver.TCPServer(("", port), ChatbotHandler) as httpd:
            print(f"\n=== Server AI Chatbot berjalan ===")
            print(f"Akses dari browser: http://localhost:{port}")
            print(f"Root: {PROJECT_ROOT}")
            print(f"---")
            print("Keterangan:")
            print("  • Ketik pesan di kolom input dan kirim (atau tekan Enter)")
            print("  • Gunakan tombol Reset untuk membersihkan riwayat")
            print("  • Panel 'Mengapa bot menjawab begini?' menampilkan jejak preprocessing")
            print("  • Tombol Analisis di halaman Analisis untuk risk scoring")
            print("  • Skenario uji bisa diakses melalui tab Pengujian")
            print("---")
            print("Tekan Ctrl+C untuk berhenti\n")

            if open_browser:
                # Tunggu sebentar agar port sudah terdaftar, baru buka browser
                import time
                time.sleep(1)
                try:
                    webbrowser.open(f"http://localhost:{port}")
                    print("✓ Browser dibuka otomatis")
                except Exception:
                    print("(!) Gagal membuka browser secara otomatis, bukalah manually")

            # Jalankan server di thread utama (blocking)
            httpd.serve_forever()
    except OSError as e:
        print(f"✗ Tidak dapat menjalankan server di port {port}: {e}")
        print("    Pastikan port 8080 tidak digunakan oleh proses lain.")
        sys.exit(1)


# --- Entry point ---
if __name__ == "__main__":
    print("Memulai server AI Chatbot Anti-Penipuan Kripto...")
    print("Pastikan folder data/, src/, dan file index.html/style.css/script.js ada.")
    run_server()
