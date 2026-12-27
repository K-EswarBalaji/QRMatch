# Website checks on the dev test collection

168 website cases; 54 have a saved safe-box visit (real links only). Blocklist: 300 links.

**Read with care.** (1) Every harmful dev case names a brand, and SayDo's brand list includes all dev brands, so 'with the claim' is the easy case; the locked final set uses brands SayDo doesn't know. (2) Made-up harmful links point to names nobody has registered, so 'unregistered' catches them; a real scam would register its name, so no-claim scores on made-up links are too kind. (3) The free OpenPhish feed keeps only the latest 300 links, so a blocklist downloaded today shares no link with yesterday's test links; it only helps if refreshed often.

## with the poster's claim

| case | links | Stop | Caution | Can't tell | Safe | right |
|---|---|---|---|---|---|---|
| harmful, made_up | 50 | 50 | 0 | 0 | 0 | 50 |
| harmful, mendeley | 19 | 19 | 0 | 0 | 0 | 19 |
| harmful, openphish | 15 | 15 | 0 | 0 | 0 | 15 |
| harmless, mendeley | 21 | 0 | 0 | 2 | 19 | 19 |
| harmless, official | 63 | 0 | 0 | 0 | 63 | 63 |

| warning sign | harmful cases | harmless cases |
|---|---|---|
| imitates_brand | 47 | 0 |
| unregistered | 44 | 0 |
| site_not_brand | 38 | 0 |
| free_hosting | 19 | 0 |
| hidden_host | 16 | 0 |
| no_answer | 14 | 2 |
| flagged_phishing | 10 | 0 |
| taken_down | 5 | 0 |
| new_website | 3 | 0 |
| page_shows_other_brand | 2 | 0 |
| ip_address | 1 | 0 |
| odd_port | 1 | 0 |

Not right: 2 (a 'Can't tell' counts as not right)

- dev-0148 harmless `https://cssbattle.dev/` claims cssbattle.dev -> Can't tell: The website didn't answer, so SayDo couldn't look at it.
- dev-0195 harmless `https://www.shutterbean.com/` claims shutterbean.com -> Can't tell: The website didn't answer, so SayDo couldn't look at it.

## no claim (bare sticker)

| case | links | Stop | Caution | Can't tell | Safe | right |
|---|---|---|---|---|---|---|
| harmful, made_up | 50 | 48 | 1 | 0 | 1 | 49 |
| harmful, mendeley | 19 | 2 | 16 | 0 | 1 | 18 |
| harmful, openphish | 15 | 11 | 3 | 1 | 0 | 14 |
| harmless, mendeley | 21 | 0 | 0 | 2 | 19 | 19 |
| harmless, official | 63 | 0 | 0 | 0 | 63 | 63 |

| warning sign | harmful cases | harmless cases |
|---|---|---|
| imitates_brand | 46 | 0 |
| unregistered | 44 | 0 |
| free_hosting | 19 | 0 |
| hidden_host | 16 | 0 |
| no_answer | 14 | 2 |
| flagged_phishing | 10 | 0 |
| taken_down | 5 | 0 |
| new_website | 3 | 0 |
| page_shows_other_brand | 2 | 0 |
| ip_address | 1 | 0 |
| odd_port | 1 | 0 |

Not right: 5 (a 'Can't tell' counts as not right)

- dev-0148 harmless `https://cssbattle.dev/` claims - -> Can't tell: The website didn't answer, so SayDo couldn't look at it.
- dev-0195 harmless `https://www.shutterbean.com/` claims - -> Can't tell: The website didn't answer, so SayDo couldn't look at it.
- dev-0264 harmful `https://tecptysv.com/` claims - -> Can't tell: The website didn't answer, so SayDo couldn't look at it.
- dev-0350 harmful `http://www.shorten.is/@authcheckportal65212877/` claims - -> Safe: 
- dev-0371 harmful `https://echallan-refund-help.top/pay` claims - -> Safe: 

