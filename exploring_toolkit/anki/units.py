"""SI formatting for card text: si(0.0212, "A") -> "21.2 mA".

Card generators work in exact numbers (fractions.Fraction or int) and format only
at the end, so a printed answer is never the result of a float rounding surprise.
"""

from decimal import ROUND_HALF_EVEN, Decimal
from fractions import Fraction

PREFIXES = [(Fraction(10**9), "G"), (Fraction(10**6), "M"), (Fraction(10**3), "k"),
            (Fraction(1), ""), (Fraction(1, 10**3), "m"), (Fraction(1, 10**6), "µ"),
            (Fraction(1, 10**9), "n"), (Fraction(1, 10**12), "p")]


def sig(value, digits=3):
    """A number rounded to `digits` significant figures, as a plain string ("21.2", "150")."""
    value = Fraction(value)
    if value == 0:
        return "0"
    d = Decimal(value.numerator) / Decimal(value.denominator)
    q = d.quantize(Decimal(1).scaleb(d.adjusted() - digits + 1), rounding=ROUND_HALF_EVEN)
    text = format(q.normalize(), "f")
    return text


def si(value, unit, digits=3):
    """value in base units -> "<number> <prefix><unit>", 1 <= number < 1000 where possible."""
    value = Fraction(value)
    if value == 0:
        return f"0 {unit}"
    mag = abs(value)
    for factor, prefix in PREFIXES:
        if mag >= factor:
            break
    else:
        factor, prefix = PREFIXES[-1]
    scaled = value / factor
    text = sig(scaled, digits)
    if Fraction(text) >= 1000 and prefix != "G":  # rounding pushed it up a decade
        i = [p for _, p in PREFIXES].index(prefix)
        factor, prefix = PREFIXES[i - 1]
        text = sig(value / factor, digits)
    return f"{text} {prefix}{unit}"


def close(a, b, rel=Fraction(1, 1000)):
    """True when a and b agree to 0.1%: an independent check on a computed answer."""
    a, b = Fraction(a), Fraction(b)
    return abs(a - b) <= rel * max(abs(a), abs(b))
