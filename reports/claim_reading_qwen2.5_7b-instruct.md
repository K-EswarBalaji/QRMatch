# Claim reading on the dev set (30 cases, text model qwen2.5:7b-instruct)

**model** = OCR + local text model picks the org; **rule** = OCR + biggest line of text (emails: sender name). 'Verdict right' uses the claim read from the picture; the checks are the same as in phase 3.

| reader | format | cases | org right | verdict right | same verdict as with the true claim |
|---|---|---|---|---|---|
| model | card | 1 | 1 | 1 | 1 |
| model | email | 4 | 4 | 4 | 4 |
| model | photo | 13 | 10 | 12 | 11 |
| model | poster | 12 | 9 | 12 | 12 |
| rule | card | 1 | 1 | 1 | 1 |
| rule | email | 4 | 4 | 4 | 4 |
| rule | photo | 13 | 6 | 10 | 6 |
| rule | poster | 12 | 4 | 11 | 9 |
| **model** | **all** | 30 | 24 | 29 | 28 |
| **rule** | **all** | 30 | 15 | 26 | 20 |

Seconds per case: model median 16.1, slowest 45.8, rule median 2.8, slowest 7.0

## Org read wrong by the model reader

- dev-0007 photo: truth 'Clean River Trust', read 'RiverTrust' (text_model)
- dev-0016 poster: truth 'Kumar Coworking', read '' (text_model)
- dev-0022 poster: truth 'Parivahan e-Challan', read '' (text_model)
- dev-0024 photo: truth 'HDFC Bank', read 'FCBank' (text_model)
- dev-0026 poster: truth 'cvedetails.com', read '' (text_model)
- dev-0027 photo: truth 'Amazon', read 'nazon' (text_model)
