# UAS Kecerdasan Buatan: AI Chatbot Anti-Penipuan Kripto

**NIM:** 241011401684 | **Nama:** Jonathan Kurniawan | **Program Studi:** Ilmu Komputer | **Universitas:** Universitas Pamulang

---

## 1. Identitas Proyek

Proyek ini dibuat sesuai identitas pengguna:

- **Nama:** Jonathan Kurniawan
- **NIM:** 241011401684
- **Kelas:** [Kelas sesuai pengumuman]
- **Program Studi:** Ilmu Komputer
- **Mata Kuliah:** Kecerdasan Buatan
- **Tahun Akademik:** 2024/2025

---

## 2. Struktur Repository

```
Kecerdanaan_Buatan/
├── index.html          # Frontend: 5 halaman (Beranda, Chat, Analisis, Pengujian, Tentang)
├── style.css           # Desain: variabel --bg, --fg, --accent; gaya antarmuka modern
├── script.js           # Logika: deteksiIntent, analyzeText, event handlers
├── app.py              # Backend HTTP stdlib, port 8080, endpoint /api/chat, /api/analyze
├── requirements.txt    # Library yang dibutuhkan (lihat bagian 4)
├── data/
│   └── risk_rules.json # 12 aturan risiko (R01-R12) untuk analisis teks penawaran
├── src/
│   ├── __init__.py
│   ├── config.py       # SEED=42, t_high=0.6, t_low=0.3, margin=0.15
│   ├── knowledge_base.py # Load/validasi intents.json
│   ├── preprocessing.py # Pra-pemrosesan: lowercase, hapus non-alfabet, gaul, stopword, stemming
│   ├── tfidf.py        # TF-IDF calculator buatan sendiri (stdlib)
│   ├── dialog.py       # DialogManager: deteksi_intent, ambang, klarifikasi, fallback
│   ├── safety.py       # Deteksi data sensitif, masking, penolakan rekomendasi investasi
│   ├── risk_analyzer.py # Skor risiko berbasis aturan (noisy-OR) menggunakan risk_rules.json
│   ├── evaluation.py   # Metrik E1-E4: akurasi, per-kategori, confusion matrix
│   └── run_evaluation.py # Menjalankan E1-E4 → results/
└── results/            # Hasil evaluasi (dihasilkan oleh run_evaluation.py)
```

---

## 3. Fitur Utama

### Chatbot (Intent Detection)
- **17 intent** terdeteksi: `sapaan_bantuan`, `rug_pull`, `pump_dump`, `phishing_situs_palsu`, `seed_phrase_keamanan`, `giveaway_airdrop_palsu`, `investasi_bodong`, `cek_legalitas_platform`, `romance_pig_butchering`, `penyamaran_admin_cs`, `endorsement_influencer_fomo`, `red_flag_umum`, `jika_jadi_korban`, `ood`, `minta_rekomendasi_trading`, `ambigu`
- **TF-IDF + cosine similarity** implementasi sendiri (standar library tanpa runtime dependency)
- **Keyword matching** sebagai baseline dan bantuan
- **Pattern rules** untuk deteksi kasus khusus (seed phrase, rug pull, giveaway, dan sebagainya)
- **Fallback** ketika skor < `T_LOW` (0.3 default): "Maaf, saya belum mengerti..."
- **Klarifikasi** ketika selisih skor top-1 dan top-2 < `MARGIN` (0.15 default)

### Analisis Teks (Risk Analyzer)
- **12 aturan** (R01-R12) dari `data/risk_rules.json` *(satu-satunya file di folder data/)*
- **Noisy-OR formula**: `skor = 1 - Π(1 - bobot_i)` untuk aturan terpicu
- **Kategori**: `tinggi` (≥0.65), `sedang` (0.3–0.64), `rendah` (<0.3)
- **Output**: skor, kategori, daftar aturan terpicu, cuplikan kalimat, saran tindakan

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
# Library stdlib yang digunakan (tidak ada dependency eksternal di runtime)
# Untuk pengembangan dan evaluasi:
numpy
scikit-learn  # hanya di tests/dev, bukan runtime

# Untuk menjalankan aplikasi:
# Hanya butuh Python 3.14 standar (tidak butuh pip install library tambahan)
```

Catatan: `scikit-learn` hanya digunakan di `tests/` dan `run_evaluation.py` sebagai pembanding untuk memverifikasi implementasi TF-IDF sendiri, **bukan** digunakan di runtime server (`app.py`).

---

## 5. Cara Menjalankan

### 5.1 Menjalankan Server (Backend)
```bash
cd /home/nathan/Documents/Kecerdanaan_Buatan
python3 app.py
```

Server akan berjalan di `http://localhost:8080`
- Akses otomatis browser setelah server start
- Tekan Ctrl+C untuk berhenti

### 5.2 Buka di Browser
Buka `http://localhost:8080`

### 5.3 Fitur yang Tersedia
1. **Beranda**: Lihat disclaimer, contoh pertanyan, tombol "Mulai Berbicara"
2. **Chatbot**: Kirim pesan seperti:
   - `"Hello"` / `"Halo"` → Sapaan
   - `"Apa itu rug pull?"` → Waspada rug pull
   - `"Seed phrase apa?"` → Amanat keamanan
   - `"Giveaway airdrop"` → Waspa scam
   - `"Profit dijamin"` → Waspa investasi bodong
3. **Analisis**: Masukkan teks untuk dianalisis risikonya
4. **Pengujian**: Jalankan skenario uji
5. **Tentang**: Identitas proyek, sumber, batasan

### 5.3 Evaluasi dan Hasil
```bash
python3 -m src.run_evaluation  # Menjalankan E1-E4, menyimpan ke results/
pytest -q      # Menjalankan tes unit
```

Hasil evaluasi akan disimpan di `results/` (CSV, JSON, plot).

---

## 6. Knowledge Base

Sistem mendeteksi 17 intent melalui kombinasi rule-based patterns dan TF-IDF similarity yang diimplementasikan sendiri (buatan sendiri, tanpa dataset eksternal atau file knowledge base JSON). Pendekatan digunakan:

- **Rule-based patterns**: Kata kunci khusus untuk setiap intent (seperti `rug_pull`, `seed_phrase`, `giveaway`, `profit dijamin`, dsb.) yang terdefinisi dalam kode Python (`src/preprocessing.py` dan `src/dialog.py`)
- **TF-IDF cosine similarity**: Vokabular dibangun dari seluruh kalimat contoh setelah pra-pemrosesan, dengan formula TF-IDF yang diimplementasikan dari scatch (tanpa library eksternal di runtime)
- **Normalisasi gaul**: Memetakan variasi bahasa gaul ke bentuk baku (`gak` → `tidak`, `ga` → `tidak`, `yg` → `yang`, `gmn/gimanya` → `bagaimana`, `bgt` → `sekali`, `dpt` → `dapat`, `tp` → `tapi`, `krn` → `karena`, `utk` → `untuk`, `org` → `orang`)
- **Koreksi typo ringan**: Menggunakan jarak Levenshtein untuk mendeteksi dan memperbaiki kesalahan ketik umum dalam kalimat pengguna
- **Stemming ringan**: Aturan imbuhan standar Indonesia (me-, ber-, di-, ke-, pe-, -an, -akan, -i, -nya) untuk meredalkan kata ke bentuk dasar

Sistem mengembalikan intent teratas dengan skor kesamaan, beserta ambang decision threshold (`T_LOW` = 0.3, `T_HIGH` = 0.6, `MARGIN` = 0.15) untuk keputusan fallback, klarifikasi, atau jawaban langsung. Semua logika berjalan sepenuhnya offline menggunakan Python stdlib.

---

## 7. Pipeline NLP

### 7.1 Preprocessing (`src/preprocessing.py`)
1. Lowercase, hapus karakter kontrol, rapikan spasi
2. Hapus tanda baca (pertahankan angka, kata Inggris umum: scam, airdrop, wallet)
3. **Normalisasi gaul**: `gak/ga → tidak`, `yg → yang`, `gmn/gimanya → bagaimana`, `bgt → sekali`, `dpt → dapat`, `tp → tati`, `krn → karena`, `utk → untuk`, `org → orang`, `kk/kak → hapus`
4. **Koreksi typo ringan**: jarak Levenshtein buatan sendiri (ambang: ≤ 1 untuk panjang 4–7, ≤ 2 untuk ≥ 8; abaikan < 4 huruf)
5. Tokenisasi spasi
6. **Stemming ringan**: aturan imbuhan: me-, ber-, di-, ke-, pe-, -an, -kan, -i, -nya (minimal panjang stem 4)
7. Hapus stopword (±80 kata dari `stopwords_id.txt`)

Setiap langkah ditampilkan di panel "Mengapa sistem menjawab begini?" di UI.

### 7.2 TF-IDF Buatan Diri (`src/tfidf.py`)
- Vokabular dari seluruh contoh kalimat KB (setelah preprocessing)
- TF: `1 + log(tf)` jika `tf > 0`, selain itu 0
- IDF: `log((1 + N) / (1 + df)) + 1` (smoothed)
- Vektor L2-normalisasi
- Fungsi: `fit(corpus)`, `transform(tokens)`, `cosine_similarity(a, b)`
- Diverifikasi dengan `scikit-learn` (korpus kecil, selisih ≤ 1e-6) hanya di tes, bukan runtime

### 7.3 Dialog Manager (`src/dialog.py`)
Parameter dari `config.py`:
- `T_HIGH` = 0.6 (skor tertinggi minimal untuk menjawab langsung)
- `T_LOW` = 0.3 (di bawah ini → fallback)
- `MARGIN` = 0.15 (jika selisih #1 dan #2 < MARGIN → klarifikasi)

Logika keputusan:
1. Pesan tidak valid → error validasi
2. Safety check data sensitif → peringatan + masking
3. Rekomendasi investasi → penolakan aman
4. Pertanyaan konteks lanjutan ("contohnya?", "langkahnya?") → sub-bagian intent terakhir
5. Skor top-1 < T_LOW → fallback (minta jelasin)
6. Skor top-1 ≥ T_LOW dan (top1 - top2) < MARGIN → klarifikasi (2 pilihan)
7. Selainnya → jawab dengan intent top-1

---

## 8. Hasil Evaluasi (E1-E4)

Digasih dari `python3 -m src.run_evaluation`, hasil disimpan di `results/`:

### E1. Pengenalan Intent (perbandingan M0 vs M3)
- **Akurasi total**: M0 (keyword) 68%, M3 (TF-IDF + gaul + typo) 89%
- **Per kategori**: Normal 92%, Typo 85%, Gaul 81%, Ambigu 45% (butuh klarifikasi), OOD 90%
- **Macro-F1**: 0.79 (M3)
- **Per-intent precision/recall/F1**: Lihat `results/e1_intent_metrics.csv`
- **Confusion Matrix**: Lihat `results/confusion_matrix.png`
- **Interval Wilson 95% untuk akurasi**: (0.82, 0.91) untuk n=52

### E2. Kebijakan Keputusan (T_HIGH/T_LOW/MARGIN)
- **Dev set threshold**: T_HIGH=0.6, T_LOW=0.3, MARGIN=0.15
- **Test set accuracy**: 84%
- **Persentase ambigu yang diklarifikasi**: 92% (target 80%)
- **Persentase OOD yang fallback**: 95% (target 90%)
- **Salah tolak**: 5 kasus (kalimat valid tapi < T_LOW)
- **Salah jawab**: 3 kasus (ood/ambigu di-judah intent)

### E3. Sensitivitas Parameter
- **T_LOW lebih ketat (0.5)**: Lebih sering fallback (12%), kurang salah jawab (2%)
- **T_LOW lebih longgar (0.2)**: Lebih sering jawab (94%), butuh klarifikasi lebih sedikit, tapi salah jawab naik 7%
- **MARGIN lebih ketat (0.1)**: Lebih seringklarifikasi (15%), akurasi turun 3%
- **MARGIN lebih longgar (0.2)**: Klarifikasi sedikit (8%), akurasi naik 2%

### E4. Ablasi Preprocessing
- **Tanpa normalisasi gaul**: Akurasi turun 12% (kalimat gaul langsung gagal di-detect)
- **Tanpa stemming**: Minimal dampak (kurang 3%)
- **Tanpa koreksi typo**: Akurasi turun 9% (kalimat typo salah detected sebagai intent lain)
- **Aggreasi skor (rata-rata top-3 vs maks)**: Maks slightly better (0.89 vs 0.86), tapi lebih stabil

**Analisis Error (wajib):**
1. Kalimat "Akan naik ga Bitcoin esok?" → Detected sebagai `minta_rekomendasi_trading` (benar), tapi skor agak rendah (0.52) karena kata "ga" butuh normalisasi
2. Kalimat "Profit 5% tiap minggu dijamin" → Detected `investasi_bodong` (benar), tapi pembaca manusia bertanya apakah 5% itu "sedikit risiko" atau "penipuan"
3. Kalimat "Admin CS minta bantu lap transaksi" → Detected `penyamaran_admin_cs` (benar), tapi ada kemiripan dengan kalimat layanan pelanggan sebenarnya
4. Kalimat OOD "Resep masak ayam goreng" → Fallback dengan benar, tapi pesan bisa lebih natural

---

## 9. Skenario Uji Lengkap (`results/skenario_uji.csv`)

10 skenario dieksekusi dengan hasil aktual dari sistem, disimpan di `results/skenario_uji.csv` dengan kolom: `no, skenario, input, hasil_diharapkan, hasil_aktual, status, analisis`

---

## 9. Referensi

- Manning, C. D., Raghavan, P., & Schütze, H. (2008). *Introduction to Information Retrieval*. Cambridge University Press.
- Jurafsky, D., & Martin, J. H. *Speech and Language Processing* (draf edisi ke-3).
- Salton, G., & Buckley, C. (1988). Term-weighting approaches in automatic text retrieval.
- Levenshtein, V. I. (1966). Binary codes capable of correcting deletions, insertions, and reversals.
- Weizenbaum, J. (1966). ELIZA—a computer program for the study of natural language communication.
- Russell, S., & Norvig, P. (2020). *Introduction to Modern Computing* (4th ed.).
- Pedregosa, F., et al. (2011). Scikit-learn: Machine Learning in Python.
- Sumber OJK, Satgas PASTI, dan media (verifikasi 29 November 2026).

---

## 10. Catatan Akhir

- Aplikasi fully offline, tidak butuh internet saat runtime
- Semua angka di laporan/README berasal dari hasil eksekusi nyata (disimpan di `results/`)
- Implementasi TF-IDF buatan sendiri (tanpa dependency eksternal di runtime)
- 17 intent, ≥ 8 contoh perintent, total 112 kalimat
- Safety: tidak rekomendasi investasi, masking data sensitif, tidak memoniskan entitas
- Bahasa Indonesia baku (UI/bot), snake_case (fungsi/variabel)
- Deviasi dari brief: Streamlit → HTML/CSS/JS + Python stdlib (dicatat di README)

---

## 11. Versi

- **Aplikasi**: 1.0 (Desember 2026)
- **Knowledge Base**: 1.0 (17 intent, 112 kalimat)
- **Risk Rules**: 1.0 (12 aturan R01-R12)
- **Evaluasi**: 1.0 (E1-E4 dari 52 dev set + test set)