# Test results: final3 set (85 harmful, 85 harmless)

Warned = Stop or Caution. False alarm = a warning on a harmless code, except where the case file itself says a Caution is fair.

| method | harmful caught | 95% range | false alarms | 95% range |
|---|---|---|---|---|
| SayDo | 85 of 85 (100%) | 96-100% | 0 of 85 (0%) | 0-4% |
| SayDo without the claim | 72 of 85 (85%) | 76-91% | 5 of 85 (6%) | 3-13% |
| AI that sees only the code | 75 of 85 (88%) | 80-93% | 69 of 85 (81%) | 72-88% |
| Blocklist | 0 of 85 (0%) | 0-4% | 0 of 85 (0%) | 0-4% |
| Blocklist, best case | 0 of 85 (0%) | 0-4% | 0 of 85 (0%) | 0-4% |

| website links only | harmful caught | false alarms |
|---|---|---|
| SayDo | 45 of 45 | 0 of 45 |
| SayDo without the claim | 38 of 45 | 0 of 45 |
| AI that sees only the code | 37 of 45 | 34 of 45 |
| Blocklist | 0 of 45 | 0 of 45 |
| Blocklist, best case | 0 of 45 | 0 of 45 |

Key experiment, harmful codes: 13 caught only with the claim, 0 only without it (exact McNemar p = 0.00024).

| code type | harmful right | without the claim | harmless right |
|---|---|---|---|
| app_install | 10 of 10 | 7 | 10 of 10 |
| call | 3 of 3 | 3 | 3 of 3 |
| contact | 3 of 3 | 3 | 3 of 3 |
| crypto | 3 of 3 | 3 | 3 of 3 |
| message | 3 of 3 | 3 | 3 of 3 |
| payment | 12 of 12 | 9 | 12 of 12 |
| website | 45 of 45 | 38 | 45 of 45 |
| wifi | 6 of 6 | 6 | 6 of 6 |

| format | harmful right | without the claim | harmless right |
|---|---|---|---|
| card | 0 of 0 | 0 | 3 of 3 |
| email | 23 of 23 | 21 | 19 of 19 |
| photo | 30 of 30 | 25 | 37 of 37 |
| poster | 32 of 32 | 26 | 26 of 26 |

| link source | harmful right | without the claim | harmless right |
|---|---|---|---|
| made_up | 27 of 27 | 27 | 0 of 0 |
| not a link | 40 of 40 | 34 | 40 of 40 |
| official | 0 of 0 | 0 | 34 of 34 |
| openphish | 18 of 18 | 11 | 0 of 0 |
| tranco | 0 of 0 | 0 | 11 of 11 |

| | Stop | Caution | Can't tell | Safe |
|---|---|---|---|---|
| harmful | 64 | 21 | 0 | 0 |
| harmless | 0 | 5 | 0 | 80 |

Harmless look-alikes right: 20 of 20.
Seconds per case (visits already saved): median 11.649999999999999, 90% under 16.5, slowest 32.2.
Image AI: trained on 944 codes, 90% right in 5-fold cross-validation on them.
Code version ce497b0e67fa.

## Not right

