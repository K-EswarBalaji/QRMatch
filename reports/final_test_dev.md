# Test results: dev set (193 harmful, 193 harmless)

Warned = Stop or Caution. False alarm = a warning on a harmless code, except where the case file itself says a Caution is fair.

| method | harmful caught | 95% range | false alarms | 95% range |
|---|---|---|---|---|
| SayDo | 193 of 193 (100%) | 98-100% | 0 of 193 (0%) | 0-2% |
| SayDo without the claim | 175 of 193 (91%) | 86-94% | 14 of 193 (7%) | 4-12% |
| AI that sees only the code | 179 of 193 (93%) | 88-96% | 154 of 193 (80%) | 74-85% |
| Blocklist | 0 of 193 (0%) | 0-2% | 0 of 193 (0%) | 0-2% |
| Blocklist, best case | 34 of 193 (18%) | 13-24% | 0 of 193 (0%) | 0-2% |

Key experiment, harmful codes: 18 caught only with the claim, 0 only without it (exact McNemar p = 7.6e-06).

| code type | harmful right | without the claim | harmless right |
|---|---|---|---|
| app_install | 18 of 18 | 12 | 18 of 18 |
| call | 7 of 7 | 7 | 7 of 7 |
| contact | 7 of 7 | 7 | 7 of 7 |
| crypto | 7 of 7 | 7 | 7 of 7 |
| message | 7 of 7 | 7 | 7 of 7 |
| payment | 42 of 42 | 33 | 42 of 42 |
| website | 84 of 84 | 81 | 82 of 84 |
| wifi | 21 of 21 | 21 | 21 of 21 |

| format | harmful right | without the claim | harmless right |
|---|---|---|---|
| card | 0 of 0 | 0 | 7 of 7 |
| email | 35 of 35 | 34 | 25 of 27 |
| photo | 75 of 75 | 67 | 75 of 75 |
| poster | 83 of 83 | 74 | 84 of 84 |

| link source | harmful right | without the claim | harmless right |
|---|---|---|---|
| made_up | 50 of 50 | 49 | 0 of 0 |
| mendeley | 19 of 19 | 18 | 19 of 21 |
| not a link | 109 of 109 | 94 | 109 of 109 |
| official | 0 of 0 | 0 | 63 of 63 |
| openphish | 15 of 15 | 14 | 0 of 0 |

| | Stop | Caution | Can't tell | Safe |
|---|---|---|---|---|
| harmful | 165 | 28 | 0 | 0 |
| harmless | 0 | 14 | 2 | 177 |

Harmless look-alikes right: 49 of 49.
Seconds per case (visits already saved): median 0.1, 90% under 0.1, slowest 10.0.
Image AI: trained on 944 codes, 90% right in 5-fold cross-validation on them.
Code version 2af5f0a6018c.

## Not right

- dev-0148 website harmless -> Can't tell: The website didn't answer, so SayDo couldn't look at it.
- dev-0195 website harmless -> Can't tell: The website didn't answer, so SayDo couldn't look at it.
