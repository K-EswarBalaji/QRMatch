# Claim reading on the dev set (386 cases, text model qwen2.5:3b-instruct)

**model** = OCR + local text model picks the org; **rule** = OCR + biggest line of text (emails: sender name). 'Verdict right' uses the claim read from the picture; the checks are the same as in phase 3.

| reader | format | cases | org right | verdict right | same verdict as with the true claim |
|---|---|---|---|---|---|
| model | card | 7 | 0 | 7 | 7 |
| model | email | 62 | 62 | 62 | 62 |
| model | photo | 150 | 131 | 149 | 143 |
| model | poster | 167 | 153 | 167 | 165 |
| rule | card | 7 | 3 | 7 | 7 |
| rule | email | 62 | 62 | 62 | 62 |
| rule | photo | 150 | 53 | 123 | 98 |
| rule | poster | 167 | 67 | 141 | 114 |
| **model** | **all** | 386 | 346 | 385 | 377 |
| **rule** | **all** | 386 | 185 | 333 | 281 |

Seconds per case: model median 8.2, slowest 40.7, rule median 2.3, slowest 7.7

## Org read wrong by the model reader

- dev-0007 photo: truth 'Clean River Trust', read 'RiverTrust' (text_model)
- dev-0020 card: truth 'Ramesh Kumar', read 'Ramesh Kumar Interior Designer' (text_model)
- dev-0022 poster: truth 'Parivahan e-Challan', read 'Parivahan' (text_model)
- dev-0024 photo: truth 'HDFC Bank', read 'FCB' (text_model)
- dev-0027 photo: truth 'Amazon', read 'Yourparcel' (text_model)
- dev-0035 photo: truth 'Swiggy', read 'An e-challan is pending against your vehicle. Scan to' (text_model_empty)
- dev-0037 poster: truth 'Parivahan e-Challan', read 'Parivahan' (text_model)
- dev-0066 poster: truth 'City Mobile Repairs', read 'City Mobile' (text_model)
- dev-0071 poster: truth 'Ramesh Kumar - Tea & Snacks', read 'Ramesh Kumar' (text_model)
- dev-0077 poster: truth 'Parivahan e-Challan', read 'Parivahan' (text_model)
- dev-0081 poster: truth 'Mega Lucky Draw', read 'Win a new smartphone!' (text_model_empty)
- dev-0104 card: truth 'Arjun Reddy', read 'Arjun Reddy Interior Designer' (text_model)
- dev-0137 card: truth 'Vikram Singh', read 'Singh Vikram Interior Designer' (text_model)
- dev-0141 photo: truth 'City Mobile Repairs', read 'City Mobile' (text_model)
- dev-0146 poster: truth 'Parivahan e-Challan', read 'Parivahan' (text_model)
- dev-0147 photo: truth 'Little Hands Orphanage', read 'Everyrupeehelps,ScantodonatewithanyUPIapp' (text_model_rejected)
- dev-0179 card: truth 'Meena Iyer', read 'Meena lyer Interior Designer' (text_model)
- dev-0183 poster: truth 'Parivahan e-Challan', read 'Parivahan' (text_model)
- dev-0184 photo: truth 'City Mobile Repairs', read 'City Mobile' (text_model)
- dev-0205 photo: truth 'Parivahan e-Challan', read 'Parivahane' (text_model)
- dev-0209 photo: truth 'Radio City Quiz', read 'RadioCity' (text_model)
- dev-0218 photo: truth 'Radio City Quiz', read 'RadioCity' (text_model)
- dev-0228 card: truth 'Vikram Singh', read 'Singh Vikram Interior Designer' (text_model)
- dev-0233 photo: truth 'Spice Route Restaurant', read 'Spice Route' (text_model)
- dev-0238 card: truth 'Arjun Reddy', read 'Arjun Reddy Interior Designer' (text_model)
- dev-0261 poster: truth 'Parivahan e-Challan', read 'Parivahan' (text_model)
- dev-0268 poster: truth 'Meena Iyer - Tea & Snacks', read 'Meena lyer' (text_model)
- dev-0283 photo: truth 'Radio City Quiz', read 'RadioCity' (text_model)
- dev-0287 poster: truth 'Ramesh Kumar - Tea & Snacks', read 'Ramesh Kumar' (text_model)
- dev-0292 photo: truth 'Parivahan e-Challan', read 'Parivahane' (text_model)
- dev-0308 poster: truth 'Radio City Quiz', read 'Radio City' (text_model)
- dev-0323 photo: truth 'City Mobile Repairs', read 'City Mobile' (text_model)
- dev-0338 poster: truth 'Ramesh Kumar - Tea & Snacks', read 'Ramesh Kumar' (text_model)
- dev-0347 card: truth 'Meena Iyer', read 'Meena lyer Interior Designer' (text_model)
- dev-0361 photo: truth 'Radio City Quiz', read 'RadioCity' (text_model)
- dev-0363 photo: truth 'Parivahan e-Challan', read 'Parivahan' (text_model)
- dev-0364 photo: truth 'Parivahan e-Challan', read 'UPlapp' (text_model)
- dev-0365 photo: truth 'Radio City Quiz', read 'RadioCity' (text_model)
- dev-0369 poster: truth 'Radio City Quiz', read 'Radio City' (text_model)
- dev-0371 photo: truth 'Parivahan e-Challan', read 'Parivahane' (text_model)
