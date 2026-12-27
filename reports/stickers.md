# Sticker-over-code check

**All pictures are computer-made** (scripts/make_sticker_images.py and QRShield v2): no real phone photos of stickers were available.
The real code under a sticker was never readable, so the existing 'two different codes' rule caught 0 of our stickers.

Two models: **close-up** (the code fills 25% or more of the picture; learned from QRShield's train split) and **poster** (everything else; learned from our build pictures plus 50 QRShield train crops whose code read is small). Each threshold is just above the highest cross-validated score of any clean training picture: poster 0.995, close-up 0.885. On our posters and photos the code fills at most 16% of the picture.

## Poster model, training pictures (cross-validated)

| truth | kind | n | warned |
|---|---|---|---|
| harmful | aligned | 87 | 1 |
| harmful | full | 321 | 107 |
| harmful | partial | 56 | 30 |
| harmful | qrshield camera | 22 | 12 |
| harmful | qrshield plain | 28 | 19 |
| harmless | own | 145 | 0 |
| harmless | printed | 319 | 0 |

## Close-up model, QRShield train split (cross-validated)

| truth | kind | n | warned |
|---|---|---|---|
| harmful | qrshield camera | 317 | 303 |
| harmful | qrshield plain | 516 | 500 |
| harmless | qrshield camera | 4242 | 0 |
| harmless | qrshield plain | 6243 | 0 |

## Part 'test' (other shops, fonts and colours; looked at once with an earlier 1% threshold rule, which warned 11 of 150 clean; poster model)

| truth | kind | n | warned |
|---|---|---|---|
| harmful | aligned | 28 | 2 |
| harmful | full | 91 | 36 |
| harmful | partial | 31 | 18 |
| harmless | own | 47 | 0 |
| harmless | printed | 103 | 0 |

## Part 'test2' (a third set of shops, fonts and colours, made after that; unseen; poster model)

| truth | kind | n | warned |
|---|---|---|---|
| harmful | aligned | 23 | 0 |
| harmful | full | 95 | 46 |
| harmful | partial | 32 | 21 |
| harmless | own | 46 | 0 |
| harmless | printed | 104 | 0 |

## Part 'devmix_test' (stickers pasted onto the even-numbered dev pictures (all layouts and photos); unseen; poster model)

| truth | kind | n | warned |
|---|---|---|---|
| harmful | aligned | 33 | 1 |
| harmful | full | 127 | 34 |
| harmless | own | 48 | 0 |
| harmless | printed | 112 | 0 |

## QRShield v2's own test split (readable codes; unseen; 3257 close-up, 202 poster model)

| truth | kind | n | warned |
|---|---|---|---|
| harmful | qrshield camera | 151 | 122 |
| harmful | qrshield plain | 278 | 254 |
| harmless | qrshield camera | 1197 | 0 |
| harmless | qrshield plain | 1833 | 0 |

Note: the number of QRShield crops mixed into the poster model (50) was chosen by comparing 50, 150 and 300 on 'test2', 'devmix_test' and QRShield's test split, so those are no longer completely unseen.

Kinds: printed = genuine code printed on the poster; own = genuine code that is itself a sticker on a plain poster;
full = fake sticker, a bit crooked; partial = smaller or shifted fake sticker; aligned = fake sticker placed straight, no shadow.
