# UAS Kecerdasan Buatan: AI Chatbot Anti-Penipuan Kripto

**NIM:** 241011401684 | **Nama:** Jonathan Kurniawan | **Program Studi:** Ilmu Komputer | **Universitas:** Universitas Pamulang

---

## 1. Identitas Proyek

Proyek ini dibuat sesuai identitas pengguna:

- **Nama:** Jonathan Kurniawan
- **NIM:** 241011401684
- **Kelas:** 05TPLP028
- **Program Studi:** Ilmu Komputer
- **Mata Kuliah:** Kecerdasan Buatan
- **Tahun Akademik:** 2024/2025

---

## 2. Struktur Repository

```
Kecerdasan_Buatan/
├── index.html              # Frontend: 5 halaman (Beranda, Chatbot, Analisis, Pengujian, Tentang)
├── style.css               # Desain antarmuka (variabel --bg, --fg, --accent, dll.)
├── script.js               # Logika frontend & panggilan API (/api/chat, /api/analyze, /api/evaluate, ...)
├── app.py                  # Backend HTTP (http.server) pada port 8080
├── requirements.txt        # Dependensi pengembangan/pengujian
├── pyproject.toml          # Konfigurasi proyek & pytest
├── README.md
├── data/
│   ├── dev_set.csv         # 38 baris data uji (normal, gaul, typo, ambigu, ood)
│   ├── intents.json        # Knowledge base: 14 intent, 141 contoh kalimat
│   ├── slang_dict.json     # Kamus normalisasi gaul/singkatan
│   ├── sources.md          # Sumber fakta OJK/Satgas PASTI + tanggal akses
│   └── stopwords_id.txt    # Daftar stopword Bahasa Indonesia
├── src/
│   ├── __init__.py
│   ├── knowledge_base.py   # Load/validasi intents.json
│   ├── preprocessing.py    # Pra-pemrosesan: lowercase, gaul, koreksi typo, stopword, stemming
│   ├── tfidf.py            # TF-IDF buatan sendiri + cosine similarity (dibandingkan scikit-learn)
│   ├── dialog.py           # DialogManager: deteksi intent, ambang, klarifikasi, fallback
│   └── safety.py           # Deteksi data sensitif, masking, analisis risiko red-flag
└── tests/
    └── test_kecerdasan_buatan.py
```

---

## 3. Fitur Utama

### Chatbot (Intent Detection)
- **14 intent** terdeteksi: `sapaan_bantuan`, `minta_rekomendasi_trading`, `rug_pull`, `pump_dump`, `phishing_situs_palsu`, `seed_phrase_keamanan`, `giveaway_airdrop_palsu`, `investasi_bodong`, `cek_legalitas_platform`, `romance_pig_butchering`, `penyamaran_admin_cs`, `endorsement_influencer_fomo`, `red_flag_umum`, `jika_jadi_korban`
- **TF-IDF + cosine similarity** implementasi sendiri (standar library tanpa runtime dependency)
- **Pattern rules** untuk deteksi kasus khusus (seed phrase, rug pull, giveaway, dan sebagainya)
- **Fallback** ketika skor < `T_LOW` (0.16 default): "Maaf, saya belum mengerti..."
- **Klarifikasi** ketika selisih skor top-1 dan top-2 < `MARGIN` (0.04 default)

### Analisis Teks (Risk Analyzer)
- **7 aturan red-flag** berbasis kata kunci di `src/safety.py` (seed phrase/OTP, janji profit pasti, giveaway palsu, transfer ke rekening pribadi, tekanan waktu/FOMO, DM admin/CS tak diminta, klaim izin OJK)
- **Skor risiko 0–100** (aturan berbobot dijumlahkan, ditambah 35 bila terdeteksi data sensitif, dibatasi maksimum 100)
- **Kategori**: `TINGGI` (skor ≥55), `SEDANG` (20–54), `RENDAH` (<20)
- **Output**: skor, tingkat, daftar indikator, deteksi data sensitif, dan saran tindakan

### Safety & Disclaimer
- **Tidak ada rekomendasi investasi**: Sistem menolak sopan dan mengalihkan ke edukasi
- **Data sensitif masking**: Jika mendeteksi seed phrase/private key → masking ke `[DISENSOR]` + peringatan
- **Tidak memoniskan entitas**: Bukan menyebut nama koin/platform sebagai penipu
- **Disclaimer**: *"Indikasi berdasarkan pola teks, bukan rekomendasi investasi. Selalu lakukan riset mandiri sebelum menginvestasikan uang."*
- **Tidak ada jaringan saat runtime**: Semua logika offline, stdlib saja

### UI / UX
- **5 halaman**: Beranda, Chatbot, Analisis, Pengujian, Tentang
- **Variabel CSS**: `--bg`, `--fg`, `--accent`, `--muted`, `--danger`, `--warning`
- **Responsive**: Menyesuaikan layar browser
- **Animasi fade-in**, focus management, scroll ke bawah otomatis

---

## 4. Requirements

```
# Runtime aplikasi (app.py + server): Python 3 standard library
#   (http.server, json, pathlib, threading, urllib)

# Pengembangan/pengujian:
scikit-learn   # dipakai src/tfidf.py sebagai pembanding implementasi TF-IDF dan di tests
pytest         # menjalankan tes unit
```

Catatan: `scikit-learn` diimpor oleh `src/tfidf.py` (fungsi pembanding `compare_with_sklearn`), sehingga perlu terpasang saat menjalankan tes. Server `app.py` sendiri memakai standard library Python.

---

## 5. Cara Menjalankan

### 5.1 Menjalankan Server (Backend)
```bash
cd /home/nathan/Documents/Kecerdasan_Buatan
python3 app.py
```

Server akan berjalan di `http://127.0.0.1:8080`
- Akses otomatis browser setelah server start (gunakan `--no-browser` untuk menonaktifkan, atau `--port 8081` untuk mengganti port)
- Tekan Ctrl+C untuk berhenti

### 5.2 Buka di Browser
Buka `http://127.0.0.1:8080`

### 5.3 Fitur yang Tersedia
1. **Beranda**: Lihat disclaimer, contoh pertanyaan, tombol "Mulai Berbicara"
2. **Chatbot**: Kirim pesan seperti:
   - `"Hello"` / `"Halo"` → Sapaan
   - `"Apa itu rug pull?"` → Waspada rug pull
   - `"Seed phrase apa?"` → Keamanan seed phrase
   - `"Giveaway airdrop"` → Waspada scam
   - `"Profit dijamin"` → Waspada investasi bodong
3. **Analisis**: Masukkan teks untuk dianalisis risikonya
4. **Pengujian**: Jalankan evaluasi `data/dev_set.csv` dan atur ambang lewat slider
5. **Tentang**: Identitas proyek, sumber, batasan

### 5.4 Evaluasi dan Pengujian
```bash
python3 -m pytest -q   # Menjalankan tes unit
```

Evaluasi dev set dijalankan dari halaman **Pengujian** di UI (atau `GET /api/evaluate`), yang mengukur akurasi in-domain, OOD, dan ambigu menggunakan `data/dev_set.csv`.

---

## 6. Knowledge Base

Sistem mendeteksi **14 intent** (lihat `data/intents.json`, total 141 contoh kalimat) yang dimuat oleh `src/knowledge_base.py`, melalui kombinasi rule-based patterns dan TF-IDF similarity yang diimplementasikan sendiri. Pendekatan yang digunakan:

- **Rule-based patterns**: Kata kunci khusus untuk setiap intent (seperti `rug_pull`, `seed_phrase`, `giveaway`, `profit dijamin`, dsb.) yang terdefinisi dalam kode Python (`src/preprocessing.py` dan `src/dialog.py`)
- **TF-IDF cosine similarity**: Vokabular dibangun dari seluruh kalimat contoh setelah pra-pemrosesan, dengan formula TF-IDF yang diimplementasikan dari scratch (tanpa library eksternal di runtime)
- **Normalisasi gaul**: Memetakan variasi bahasa gaul ke bentuk baku (`gak` → `tidak`, `ga` → `tidak`, `yg` → `yang`, `gmn/gimanya` → `bagaimana`, `bgt` → `sekali`, `dpt` → `dapat`, `tp` → `tapi`, `krn` → `karena`, `utk` → `untuk`, `org` → `orang`)
- **Koreksi typo ringan**: Menggunakan jarak Levenshtein untuk mendeteksi dan memperbaiki kesalahan ketik umum dalam kalimat pengguna
- **Stemming ringan**: Aturan imbuhan standar Indonesia (me-, ber-, di-, ke-, pe-, -an, -akan, -i, -nya) untuk mereduksi kata ke bentuk dasar

Sistem mengembalikan intent teratas dengan skor kesamaan, beserta ambang keputusan (`T_LOW` = 0.16, `T_HIGH` = 0.24, `MARGIN` = 0.04) untuk keputusan fallback, klarifikasi, atau jawaban langsung. Semua logika berjalan sepenuhnya offline menggunakan Python stdlib.

---

## 7. Pipeline NLP

### 7.1 Preprocessing (`src/preprocessing.py`)
1. Lowercase, hapus karakter kontrol, rapikan spasi
2. Hapus tanda baca (pertahankan angka, kata Inggris umum: scam, airdrop, wallet)
3. **Normalisasi gaul**: `gak/ga → tidak`, `yg → yang`, `gmn/gimanya → bagaimana`, `bgt → sekali`, `dpt → dapat`, `tp → tapi`, `krn → karena`, `utk → untuk`, `org → orang`
4. **Koreksi typo ringan**: jarak Levenshtein buatan sendiri (ambang: ≤ 1 untuk panjang 4–7, ≤ 2 untuk ≥ 8; abaikan < 4 huruf)
5. Tokenisasi spasi
6. **Stemming ringan**: aturan imbuhan: me-, ber-, di-, ke-, pe-, -an, -kan, -i, -nya (minimal panjang stem 4)
7. Hapus stopword dari `stopwords_id.txt`

### 7.2 TF-IDF Buatan Diri (`src/tfidf.py`)
- Vokabular dari seluruh contoh kalimat KB (setelah preprocessing)
- TF: `1 + log(tf)` jika `tf > 0`, selain itu 0
- IDF: `log((1 + N) / (1 + df)) + 1` (smoothed)
- Vektor L2-normalisasi
- Menyediakan kelas `TfidfBuatan`, fungsi `cosine_similarity`, dan `compare_with_sklearn` untuk membandingkan hasil dengan `scikit-learn` (dipakai di tes, bukan runtime)

### 7.3 Dialog Manager (`src/dialog.py`)
Parameter default (dapat diubah lewat slider UI atau `POST /api/config`):
- `T_HIGH` = 0.24 (skor tinggi untuk menjawab langsung)
- `T_LOW` = 0.16 (di bawah ini → fallback)
- `MARGIN` = 0.04 (jika selisih #1 dan #2 < MARGIN → klarifikasi)

Logika keputusan:
1. Pesan tidak valid → error validasi
2. Safety check data sensitif → peringatan + masking
3. Rekomendasi investasi → penolakan aman
4. Pertanyaan konteks lanjutan ("contohnya?", "langkahnya?") → sub-bagian intent terakhir
5. Skor top-1 < T_LOW → fallback (minta penjelasan)
6. Skor top-1 ≥ T_LOW dan (top1 - top2) < MARGIN → klarifikasi (2 pilihan)
7. Selainnya → jawab dengan intent top-1

---

## 8. Hasil Evaluasi (`data/dev_set.csv`)

Evaluasi dijalankan dari halaman **Pengujian** pada UI (atau `GET /api/evaluate`), yang menjalankan `DialogManager` terhadap seluruh baris `data/dev_set.csv` dan mengembalikan akurasi in-domain, OOD, dan ambigu beserta detail per kalimat.

Data `dev_set.csv` (38 kalimat): normal 12, gaul 15, typo 3, ambigu 2, OOD 6.

Dengan ambang default (`T_HIGH` = 0.24, `T_LOW` = 0.16, `MARGIN` = 0.04):

- **E1. Pengenalan intent (in-domain)**: 30/30 benar (100%)
- **E2. Kebijakan keputusan**: OOD → fallback 6/6 (100%); ambigu → klarifikasi valid 2/2 (100%)
- **E3. Sensitivitas ambang**: ambang dapat diubah via slider UI atau `POST /api/config` (mis. `T_LOW` lebih tinggi → lebih sering fallback; lebih rendah → lebih sering menjawab langsung)
- **E4. Ablasi preprocessing**: normalisasi gaul, koreksi typo Levenshtein, dan stemming ringan di `src/preprocessing.py` memengaruhi hasil deteksi intent

Catatan: angka di atas dihasilkan langsung oleh implementasi saat ini; jalankan ulang lewat halaman Pengujian untuk memverifikasi.

---

## 9. Pengujian

```bash
python3 -m pytest -q
```

- Tes otomatis: `tests/test_kecerdasan_buatan.py`
- Evaluasi dev set: halaman **Pengujian** di UI atau `GET /api/evaluate`

---

## 10. Referensi

- Manning, C. D., Raghavan, P., & Schütze, H. (2008). *Introduction to Information Retrieval*. Cambridge University Press.
- Jurafsky, D., & Martin, J. H. *Speech and Language Processing* (draf edisi ke-3).
- Salton, G., & Buckley, C. (1988). Term-weighting approaches in automatic text retrieval.
- Levenshtein, V. I. (1966). Binary codes capable of correcting deletions, insertions, and reversals.
- Weizenbaum, J. (1966). ELIZA—a computer program for the study of natural language communication.
- Russell, S., & Norvig, P. (2020). *Artificial Intelligence: A Modern Approach*.
- Pedregosa, F., et al. (2011). Scikit-learn: Machine Learning in Python.
- Sumber OJK, Satgas PASTI, dan media (lihat `data/sources.md`).

---

## 11. Catatan Akhir

- Aplikasi fully offline, tidak butuh internet saat runtime
- Angka pada evaluasi berasal dari eksekusi nyata terhadap `data/dev_set.csv`
- Implementasi TF-IDF buatan sendiri (tanpa dependency eksternal di runtime)
- 14 intent, total 141 contoh kalimat
- Safety: tidak rekomendasi investasi, masking data sensitif, tidak memoniskan entitas
- Bahasa Indonesia baku (UI/bot), snake_case (fungsi/variabel)
- Deviasi dari brief: Streamlit → HTML/CSS/JS + Python stdlib (dicatat di README)

---

## 12. Versi

- **Aplikasi**: 1.0 (Desember 2026)
- **Knowledge Base**: 1.0 (14 intent, 141 kalimat)
- **Analisis Risiko**: 1.0 (7 aturan red-flag)
- **Evaluasi**: 1.0 (dev set 38 kalimat)
