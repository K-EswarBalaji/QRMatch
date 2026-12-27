# Payment rules on BanglaQR-Quish (not used to write the rules)

Random sample, seed 7: 500 codes per attack type and 1000 harmless codes.

| code type | Stop | Caution | Safe | unreadable |
|---|---|---|---|---|
| benign_valid | 0 | 0 | 1000 | 0 |
| payment_redirection | 0 | 0 | 500 | 0 |
| provider_gui_url_injection | 500 | 0 | 0 | 0 |

A redirected payment keeps the merchant's name and only changes the account number, so nothing in the code itself gives it away. Catching it needs the photo: a sticker over the real code, or an account number printed on the poster that differs from the one in the code.
