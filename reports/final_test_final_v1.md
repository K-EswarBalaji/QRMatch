# Test results: final set (82 harmful, 82 harmless)

Warned = Stop or Caution. False alarm = a warning on a harmless code, except where the case file itself says a Caution is fair.

| method | harmful caught | 95% range | false alarms | 95% range |
|---|---|---|---|---|
| SayDo | 82 of 82 (100%) | 96-100% | 11 of 82 (13%) | 8-22% |
| SayDo without the claim | 72 of 82 (88%) | 79-93% | 6 of 82 (7%) | 3-15% |
| AI that sees only the code | 73 of 82 (89%) | 80-94% | 66 of 82 (80%) | 71-88% |
| Blocklist | 0 of 82 (0%) | 0-4% | 0 of 82 (0%) | 0-4% |
| Blocklist, best case | 15 of 82 (18%) | 11-28% | 0 of 82 (0%) | 0-4% |

| website links only | harmful caught | false alarms |
|---|---|---|
| SayDo | 36 of 36 | 1 of 36 |
| SayDo without the claim | 32 of 36 | 0 of 36 |
| AI that sees only the code | 29 of 36 | 27 of 36 |
| Blocklist | 0 of 36 | 0 of 36 |
| Blocklist, best case | 15 of 36 | 0 of 36 |

Key experiment, harmful codes: 10 caught only with the claim, 0 only without it (exact McNemar p = 0.002).

| code type | harmful right | without the claim | harmless right |
|---|---|---|---|
| app_install | 7 of 7 | 5 | 0 of 7 |
| call | 3 of 3 | 3 | 3 of 3 |
| contact | 3 of 3 | 3 | 3 of 3 |
| crypto | 3 of 3 | 3 | 0 of 3 |
| message | 3 of 3 | 3 | 3 of 3 |
| payment | 18 of 18 | 14 | 18 of 18 |
| website | 36 of 36 | 32 | 35 of 36 |
| wifi | 9 of 9 | 9 | 9 of 9 |

| format | harmful right | without the claim | harmless right |
|---|---|---|---|
| card | 0 of 0 | 0 | 3 of 3 |
| email | 17 of 17 | 16 | 13 of 13 |
| photo | 35 of 35 | 31 | 21 of 26 |
| poster | 30 of 30 | 25 | 34 of 40 |

| link source | harmful right | without the claim | harmless right |
|---|---|---|---|
| made_up | 21 of 21 | 20 | 0 of 0 |
| mendeley | 9 of 9 | 7 | 8 of 9 |
| not a link | 46 of 46 | 40 | 36 of 46 |
| official | 0 of 0 | 0 | 27 of 27 |
| openphish | 6 of 6 | 5 | 0 of 0 |

| | Stop | Caution | Can't tell | Safe |
|---|---|---|---|---|
| harmful | 64 | 18 | 0 | 0 |
| harmless | 4 | 13 | 0 | 65 |

Harmless look-alikes right: 21 of 21.
Seconds per case (visits already saved): median 7.15, 90% under 12.1, slowest 21.8.
Image AI: trained on 944 codes, 90% right in 5-fold cross-validation on them.
Code version 2af5f0a6018c.

## Not right

- final-0008 crypto harmless -> Stop: The wallet in the code is different from the one printed on the poster.
- final-0017 app_install harmless -> Caution: SayDo couldn't confirm that com.jio.myjio is Jio's app; check the developer's name in the store.
- final-0019 website harmless -> Stop: The code says notion.so, but the link goes to notion.com, which is not notion.so's website (it only borrows the name).
- final-0038 app_install harmless -> Caution: SayDo couldn't confirm that com.flipkart.android is Flipkart's app; check the developer's name in the store.
- final-0052 app_install harmless -> Caution: SayDo couldn't confirm that net.one97.paytm is Paytm's app; check the developer's name in the store.
- final-0071 app_install harmless -> Caution: SayDo couldn't confirm that com.csam.icici.bank.imobile is ICICI Bank's app; check the developer's name in the store.
- final-0072 app_install harmless -> Caution: SayDo couldn't confirm that com.flipkart.android is Flipkart's app; check the developer's name in the store.
- final-0083 app_install harmless -> Caution: SayDo couldn't confirm that com.jio.myjio is Jio's app; check the developer's name in the store.
- final-0103 crypto harmless -> Stop: The wallet in the code is different from the one printed on the poster.
- final-0124 app_install harmless -> Caution: SayDo couldn't confirm that net.one97.paytm is Paytm's app; check the developer's name in the store.
- final-0159 crypto harmless -> Stop: The wallet in the code is different from the one printed on the poster.
