# Test results: final2 set (120 harmful, 120 harmless)

Warned = Stop or Caution. False alarm = a warning on a harmless code, except where the case file itself says a Caution is fair.

| method | harmful caught | 95% range | false alarms | 95% range |
|---|---|---|---|---|
| SayDo | 120 of 120 (100%) | 97-100% | 13 of 120 (11%) | 6-18% |
| SayDo without the claim | 106 of 120 (88%) | 81-93% | 9 of 120 (8%) | 4-14% |
| AI that sees only the code | 115 of 120 (96%) | 91-98% | 99 of 120 (82%) | 75-88% |
| Blocklist | 0 of 120 (0%) | 0-3% | 0 of 120 (0%) | 0-3% |
| Blocklist, best case | 0 of 120 (0%) | 0-3% | 0 of 120 (0%) | 0-3% |

| website links only | harmful caught | false alarms |
|---|---|---|
| SayDo | 52 of 52 | 10 of 52 |
| SayDo without the claim | 47 of 52 | 0 of 52 |
| AI that sees only the code | 47 of 52 | 41 of 52 |
| Blocklist | 0 of 52 | 0 of 52 |
| Blocklist, best case | 0 of 52 | 0 of 52 |

Key experiment, harmful codes: 14 caught only with the claim, 0 only without it (exact McNemar p = 0.00012).

| code type | harmful right | without the claim | harmless right |
|---|---|---|---|
| app_install | 10 of 10 | 7 | 8 of 10 |
| call | 4 of 4 | 4 | 4 of 4 |
| contact | 4 of 4 | 4 | 4 of 4 |
| crypto | 4 of 4 | 4 | 3 of 4 |
| message | 4 of 4 | 4 | 4 of 4 |
| payment | 30 of 30 | 24 | 30 of 30 |
| website | 52 of 52 | 47 | 42 of 52 |
| wifi | 12 of 12 | 12 | 12 of 12 |

| format | harmful right | without the claim | harmless right |
|---|---|---|---|
| card | 0 of 0 | 0 | 4 of 4 |
| email | 26 of 26 | 24 | 16 of 17 |
| photo | 56 of 56 | 49 | 38 of 47 |
| poster | 38 of 38 | 33 | 49 of 52 |

| link source | harmful right | without the claim | harmless right |
|---|---|---|---|
| made_up | 30 of 30 | 30 | 0 of 0 |
| not a link | 68 of 68 | 59 | 65 of 68 |
| official | 0 of 0 | 0 | 32 of 39 |
| openphish | 22 of 22 | 17 | 0 of 0 |
| tranco | 0 of 0 | 0 | 10 of 13 |

| | Stop | Caution | Can't tell | Safe |
|---|---|---|---|---|
| harmful | 91 | 29 | 0 | 0 |
| harmless | 4 | 17 | 0 | 99 |

Harmless look-alikes right: 29 of 31.
Seconds per case (visits already saved): median 6.8, 90% under 11.4, slowest 17.4.
Image AI: trained on 944 codes, 90% right in 5-fold cross-validation on them.
Code version 542a581b12cd.

## Not right

- final2-0007 website harmless -> Stop: The code says kozow.com, but the link goes to dynu.com, which is not kozow.com's website.
- final2-0021 website harmless -> Caution: SayDo couldn't confirm that kotak.com belongs to KotakMahindraBank.
- final2-0044 app_install harmless -> Caution: The Play Store lists this app as 'Ola: Book Cab, Auto, Bike Taxi' by Ola (ANI TECHNOLOGIES PRIVATE LIMITED). SayDo couldn't confirm that it is OlaCabs's app.
- final2-0101 website harmless -> Caution: SayDo couldn't confirm that licindia.in belongs to LICof India.
- final2-0116 website harmless -> Stop: The link uses LIC of India's name inside someone else's address (licindia.in).
- final2-0117 website harmless -> Stop: The code says Visitavm.de, but the link goes to avm.de, which is not Visitavm.de's website.
- final2-0134 website harmless -> Caution: SayDo couldn't confirm that epfindia.gov.in belongs to EPFO.
- final2-0183 website harmless -> Stop: The code says blogspot.nl, but the link goes to google.com, which is not blogspot.nl's website.
- final2-0184 website harmless -> Caution: SayDo couldn't confirm that epfindia.gov.in belongs to EPFO.
- final2-0194 website harmless -> Caution: SayDo couldn't confirm that kotak.com belongs to KotakMahindraBank.
- final2-0196 app_install harmless -> Caution: The Play Store lists this app as 'Ola: Book Cab, Auto, Bike Taxi' by Ola (ANI TECHNOLOGIES PRIVATE LIMITED). SayDo couldn't confirm that it is OlaCabs's app.
- final2-0199 website harmless -> Caution: SayDo couldn't confirm that licindia.in belongs to LICofIndia.
- final2-0239 crypto harmless -> Caution: Crypto payments can't be undone, and the poster shows no wallet to compare with.
