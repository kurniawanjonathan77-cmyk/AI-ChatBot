# AI Anti-Penipuan Kripto — Kecerdasan Buatan

**Penulis:** Jonathan Kurniawan (NIM `241011401684`)  
**Mata Kuliah:** Kecerdasan Buatan

Chatbot edukasi anti-penipuan aset kripto berbasis rujukan resmi **OJK**, **Satgas PASTI**, dan **IASC OJK**, dibangun dengan arsitektur **HTML/CSS/JS** pada frontend dan **Python** (`http.server`, TF-IDF *from scratch*) pada backend.

> **Catatan Arsitektur (Deviasi dari Brief Streamlit):** Aplikasi menggunakan antarmuka web HTML/CSS/JavaScript (`index.html`, `style.css`, `script.js`) yang dilayani langsung oleh backend Python `app.py` tanpa dependensi web framework eksternal.

## Struktur Proyek

- `app.py`: Server HTTP Python (`ThreadingHTTPServer`) pada port `8080` yang melayani UI dan API (`/api/chat`, `/api/analyze`, `/api/config`, `/api/reset`, `/api/intents`, `/api/evaluate`).
- `index.html`, `style.css`, `script.js`: Antarmuka web interaktif (Beranda, Chatbot, Analisis Risiko Kalimat, Pengujian `dev_set.csv`, Tentang, serta slider ambang `T_HIGH` / `T_LOW` / `MARGIN`).
- `src/knowledge_base.py`: Memuat dan memvalidasi `data/intents.json`.
- `src/preprocessing.py`: Pipeline pra-pemrosesan teks Bahasa Indonesia (normalisasi, slang, koreksi typo Levenshtein, stopword, stemming ringan).
- `src/tfidf.py`: Implementasi `TfidfBuatan` & `cosine_similarity` beserta pembanding `scikit-learn`.
- `src/safety.py`: Deteksi data sensitif (`seed phrase`, `private key`, OTP/PIN, hex 64 karakter, pola 12/24 kata), masking `[DISENSOR]`, penolakan rekomendasi trading, dan *risk scoring* kalimat.
- `src/dialog.py`: `DialogManager` dengan kebijakan `jawab` / `klarifikasi` / `fallback` serta tindak lanjut multi-giliran.
- `data/`: `intents.json` (14 intent), `slang_dict.json`, `stopwords_id.txt`, `dev_set.csv`, dan `sources.md`.

## Cara Menjalankan

```bash
cd /home/nathan/Documents/Kecerdasan_Buatan
python3 app.py
```

Buka `http://127.0.0.1:8080` di browser (gunakan `--no-browser` jika tidak ingin membuka tab otomatis, atau `--port 8081` untuk mengganti port).

Untuk menjalankan pengujian otomatis:

```bash
python3 -m pytest -v
```
