# Phase 1 check: finding, reading and sorting QR codes

Run on 2026-12-22 01:10.

### Generated codes with photo-like damage
Every action type, placed on a poster and tilted, rotated, blurred, unevenly lit, noisy and JPEG-compressed.

- Images: 280
- At least one code read: **280 (100.0%)**
- Read **and** sorted into the right action type: **280 (100.0%)**
- Read text exactly matches what was encoded: 280 (100.0%)
- Action types found: website 40, payment 40, wifi 40, app_install 40, contact 40, crypto 40, message 20, call 20

| Action type | Images | Read and sorted correctly |
|---|---|---|
| app_install | 40 | 40 (100%) |
| call | 20 | 20 (100%) |
| contact | 40 | 40 (100%) |
| crypto | 40 | 40 (100%) |
| message | 20 | 20 (100%) |
| payment | 40 | 40 (100%) |
| website | 40 | 40 (100%) |
| wifi | 40 | 40 (100%) |

### Mendeley 1,000 harmful and harmless link QR images


- Images: 1000
- At least one code read: **1000 (100.0%)**
- Read **and** sorted into the right action type: **1000 (100.0%)**
- Action types found: website 1000

### BanglaQR-Quish (5,000 images sampled from 50,000)
Merchant payment codes in the EMV format; harmful ones have a changed account or an injected link.

- Images: 5000
- At least one code read: **5000 (100.0%)**
- Read **and** sorted into the right action type: **5000 (100.0%)**
- Action types found: payment 5000

### Real photos of QR codes on different surfaces (911 photos)

'flat' and 'random' are real phone photos (random = bent, folded, curved surfaces); 'synthetic_small' are small computer-made codes. The right text comes from the clean original each photo shows (photos without an annotation have no answer).

| Folder | Photos | Code read | Read text is exactly right |
|---|---|---|---|
| flat | 42 | 42 (100%) | 42 of 42 (100%) |
| random | 50 | 34 (68%) | 34 of 50 (68%) |
| synthetic_small | 819 | 819 (100%) | 819 of 819 (100%) |
- Photos with no code read: 16 (e.g. IMG_20191229_201332.jpg, IMG_20191229_201422.jpg, IMG_20191229_204134.jpg, IMG_20191229_204335.jpg, IMG_20191229_204402.jpg)
- Action types found: text 819, website 76

Total time: 1075 s.