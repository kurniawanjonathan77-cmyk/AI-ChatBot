#!/usr/bin/env python3
"""Verifikasi integritas data: pastikan tidak ada duplikat kalimat antara KB (intents.json)
dan file dev_set.csv / test_set.csv setelah normalisasi.

Keluar dengan:
- Status LUAS jika semua bersih
- Daftar peringatan jika ditemukan duplikat
- AssertionError jika pelanggaran serius
"""

import json, csv, sys, pathlib, re

PROJECT_ROOT = pathlib.Path(__file__).parent.parent
KB_PATH = PROJECT_ROOT / "data" / "intents.json"
DEV_PATH = PROJECT_ROOT / "data" / "dev_set.csv"
TEST_PATH = PROJECT_ROOT / "data" / "test_set.csv"

# 1. Muat kalimat KB
with open(KB_PATH, "r", encoding="utf-8") as f:
    kb_data = json.load(f)

kb_calims = set()
for intent in kb_data["intents"]:
    for kalimat in intent["contoh_kalimat"]:
        # normalisasi: lower + strip + hapus karakter ekstra
        normalized = re.sub(r"[^a-z0-9\s]", " ", kalimat.lower()).strip()
        kb_calims.add(normalized)

print(f"[1] KB kalims: {len(kb_calims)}")

# 2. Baca dev_set.csv
dev_calims = set()
dev_dups = []
with open(DEV_PATH, "r", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    for row in reader:
        kalimat = row["kalimat"]
        normalized = re.sub(r"[^a-z0-9\s]", " ", kalimat.lower()).strip()
        dev_calims.add(normalized)
        if normalized in kb_calims:
            dev_dups.append(("dev", kalimat, normalized))

print(f"[2] Dev kalims: {len(dev_calims)}")

# 3. Baca test_set.csv
test_calims = set()
test_dups = []
with open(TEST_PATH, "r", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    for row in reader:
        kalimat = row["kalimat"]
        normalized = re.sub(r"[^a-z0-9\s]", " ", kalimat.lower()).strip()
        test_calims.add(normalized)
        if normalized in kb_calims:
            test_dups.append(("test", kalimat, normalized))

print(f"[3] Test kalims: {len(test_calims)}")

# 4. Cek duplikat antar dev & test
cross_dups = []
for cal in dev_calims:
    if cal in test_calims:
        cross_dups.append(("cross-dev-test", cal))

print(f"[4] Cross-duplikat dev-test: {len(cross_dups)}")

# 5. Ringkasan
print("\n=== RINGKASAN ===")
print(f"Total KB: {len(kb_calims)}")
print(f"Total Dev: {len(dev_calims)}")
print(f"Total Test: {len(test_calims)}")

all_warnings = []

if dev_dups:
    print(f"\n⚠️  DEV SET Duplikat dengan KB ({len(dev_dups)} baris):")
    for source, orig, norm in dev_dups[:10]:
        print(f"   - '{orig[:60]}...'")
    all_warnings.append(f"Dev-Set KB overlap: {len(dev_dups)} baris")

if test_dups:
    print(f"\n⚠️  TEST SET Duplikat dengan KB ({len(test_dups)} baris):")
    for source, orig, norm in test_dups[:10]:
        print(f"   - '{orig[:60]}...'")
    all_warnings.append(f"Test-Set KB overlap: {len(test_dups)} baris")

if cross_dups:
    print(f"\n⚠️  Cross-duplikat dev-test: {len(cross_dups)} baris")
    all_warnings.append(f"Cross-dev-test overlap: {len(cross_dups)} baris")

if not dev_dups and not test_dups and not cross_dups:
    print("✅ Semua bersih — tidak ada duplikat terdeteksi.")
else:
    print("\n❌ ADA YANG HARUS DIPerbaiki:")
    for w in all_warnings:
        print(f"   - {w}")
    sys.exit(1)

print("\n✅ Verifikasi selesai.")