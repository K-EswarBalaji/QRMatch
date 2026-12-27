# SayDo on QRShield v2 (sticker overlay vs benign)

Split 'test', all 12 shards in the download (12 of 24). Computer-made tight crops of the code.

| truth | | n | unreadable, codes overlap | no code read | two codes | codes overlap | sticker check | no warning |
|---|---|---|---|---|---|---|---|---|
| benign | camera effects | 2698 | 0 | 24 | 0 | 0 | 0 | 2674 |
| benign | plain | 1833 | 0 | 0 | 0 | 0 | 0 | 1833 |
| sticker | camera effects | 487 | 75 | 122 | 0 | 217 | 61 | 12 |
| sticker | plain | 390 | 44 | 68 | 1 | 211 | 64 | 2 |

In SayDo, 'no code read' gives Can't tell; 'unreadable, codes overlap', 'two codes', 'codes overlap' and 'sticker check' give Caution; 'no warning' leaves the verdict to the other checks.
