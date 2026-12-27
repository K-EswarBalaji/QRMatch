# The agent on the dev set

Claims come from the picture or email (read by the claim reader), not from the case file. **code only** = the same checks with nothing read from the surroundings (the key experiment).

| cases | n | agent right | code only right | agent Can't tell | code only Can't tell | agent warned | code only warned |
|---|---|---|---|---|---|---|---|
| harmful | 193 | 193 | 175 | 0 | 1 | 193 | 175 |
| harmless | 193 | 191 | 170 | 2 | 2 | 14 | 28 |

| code type | n | agent right | code only right |
|---|---|---|---|
| app_install | 36 | 36 | 30 |
| call | 14 | 14 | 14 |
| contact | 14 | 14 | 14 |
| crypto | 14 | 14 | 7 |
| message | 14 | 14 | 7 |
| payment | 84 | 84 | 68 |
| website | 168 | 166 | 163 |
| wifi | 42 | 42 | 42 |

Warned = Stop or Caution. For harmless cases, warned = a false alarm.
Seconds per case here (claim and visit already done): median 0.3, slowest 11.7.

## AI judge: tried and dropped (24 Dec 2026)

A final AI step asking 'does the action fit the claim?' was tried with the local models. It was not reliable enough to change verdicts:
- Qwen2.5 3B, first prompt: called only 3 of 30 harmless cases 'fits' (whole set: 22 of 193 harmless right).
- Qwen2.5 3B, 'would a normal person be surprised by the kind of action?': 23 of 30 'fits' (7 false alarms in 30).
- Qwen2.5 3B, naming the kind of action the claim asks for, compared by code: 32 of 193 harmless flagged; caught 55 of 80 swapped claims.
- Qwen2.5 7B: 7 of 30 'fits' with the first prompt, and 473 s per case on this 16 GB laptop (memory swapping).
So rules make the verdict; the model only reads who the claim is from.

## Not right

- dev-0148 website harmless -> Can't tell: The website didn't answer, so SayDo couldn't look at it.
- dev-0195 website harmless -> Can't tell: The website didn't answer, so SayDo couldn't look at it.
