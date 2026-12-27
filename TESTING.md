# Build and test record

How QRMatch was built and tested, phase by phase. For what it is and how to run it, see [README.md](README.md).

The raw logs, datasets and shop-by-shop results are not in this repository.

## Phase 1: find, read and sort QR codes

```
.venv\Scripts\python scripts\download_datasets.py     # data/raw, resumable
.venv\Scripts\python -m pytest -q
.venv\Scripts\python scripts\check_phase1.py          # writes reports/phase1_check.md
```

- `saydo/decode.py`: finds and reads every QR code in a photo, screenshot, PDF or email (.eml).
- `saydo/actions.py`: sorts the code's text into what it does (website, payment, wifi, app_install,
  message, call, contact, crypto, text, other) and pulls out the details (payee, network name, and so on).

Not downloaded automatically: CIC-Trap4Phish (its site needs a registration form). The Trad & Chehab
dataset is downloaded but stored as pickle files, which can run code when opened; it is not loaded yet.

### Phase 1 result (2026-12-22, `reports/phase1_check.md`)

| Set | Codes | Read and sorted correctly |
|---|---|---|
| Generated, all action types, photo-like damage | 280 | 280 (100%) |
| Mendeley link codes | 1,000 | 1,000 (100%) |
| BanglaQR payment codes (sample) | 5,000 | 5,000 (100%) |
| Real photos, flat surfaces | 42 | 42 (100%) |
| Real photos, bent or curved surfaces | 50 | 34 (68%) |
| Small computer-made codes on surfaces | 819 | 819 (100%) |
| **All** | **7,191** | **7,175 (99.8%)**, target was 95% |

No code was ever read with the wrong text. The 16 misses are large codes wrapped tightly around tubes or bent
surfaces; the app will answer "Can't tell, please photograph the code flat and straight on" for these.

## Phase 2: QR-in-Context test collection

```
.venv\Scripts\python scripts\build_benchmark.py --split dev     # 386 cases -> data/benchmark/dev, reports/benchmark_dev.md
.venv\Scripts\python scripts\build_benchmark.py --split final   # 164 cases, held-out brands/layouts/wording; checked once in phase 6
.venv\Scripts\python scripts\make_sticker_sheet.py              # Sticker_Photo_Sheet.pdf to print and photograph
.venv\Scripts\python scripts\add_sticker_photos.py              # adds the photos as data/benchmark/dev/sticker_cases.jsonl
```

Each case is a poster, a phone-like photo of a poster, a business card or an email (.eml, sometimes with the code
inside a PDF attachment), with the answer, the mismatch types and the expected reason written in `cases.jsonl`.
Every code is read back by the phase 1 decoder while building; 0 problems in both sets.

## Phase 6: tests on unseen cases

```
.venv\Scripts\python scripts\final_test.py --split final3    # scans each case once, then only re-scores; also final2, dev
```

| Unseen set | Harmful caught | False alarms | Report |
|---|---|---|---|
| 1. final (164), first version | 82 of 82 | 11 of 82 (13%) | `reports/final_test_final_v1.md` |
| 2. final2 (240), after the first fixes | 120 of 120 | 13 of 120 (11%) | `reports/final_test_final2.md` |
| 3. final3 (170), after the second fixes | 85 of 85 | 0 of 85 (likely range 0-4%) | `reports/final_test_final3.md` |

Those sets use fairly well-known companies. Genuine small shops (OpenStreetMap, India; new shops in each run):

| Run | Shops | Safe | Caution | Stop | Can't tell | Safe, when the website works |
|---|---|---|---|---|---|---|
| 1. before the fix | 60 | 18 | 18 | 22 | 2 | 18 of 44 |
| 2. after the first fix | 100 | 49 | 45 | 3 | 3 | 49 of 75 |
| 3. after more fixes | 100 | 44 | 49 | 0 | 7 | 44 of 68 |
| 4. fewer Cautions | 100 | 53 | 35 | 0 | 12 | 53 of 67 |

After run 4, website builders such as Squarespace were added to the free hosts: 52 Safe, 36 Caution on the same saved visits.

```
.venv\Scripts\python scripts\small_shop_test.py --n 100 --seed 5   # new shops for each seed, about 15 minutes
.venv\Scripts\python scripts\check_shops.py 1 2 3 4                # re-check saved visits, plus harmful pairings
.venv\Scripts\python scripts\recheck_saved.py final3               # after a rule change: did any earlier case get worse?
```

Without reading the poster, the third test gives 72 of 85 caught and 5 of 85 false alarms. The posters are
computer-made; only two real phone photos have been checked. Newest live test, links with no poster:
40 of 60 phishing links warned, 0 false alarms on 40 popular sites.
