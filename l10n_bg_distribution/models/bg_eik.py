"""Bulgarian company identifier (EIK, also called the BULSTAT code).

A legal entity has a 9-digit EIK; a branch has a 13-digit one, made of the
9 digits of the company and 4 more. The VAT number of a legal entity is "BG"
followed by its 9-digit EIK.
"""
import re

_WEIGHTS_9 = ((1, 2, 3, 4, 5, 6, 7, 8), (3, 4, 5, 6, 7, 8, 9, 10))
_WEIGHTS_13 = ((2, 7, 3, 5), (4, 9, 5, 7))


def compact_eik(value):
    """Digits only: the "BG" prefix, spaces, dots and dashes are removed."""
    value = (value or "").strip().upper()
    if value.startswith("BG"):
        value = value[2:]
    return re.sub(r"[\s.\-/]", "", value)


def _check_digit(digits, weight_sets):
    """Weighted sum modulo 11; a remainder of 10 retries with the second weights, then gives 0."""
    for weights in weight_sets:
        remainder = sum(w * d for w, d in zip(weights, digits)) % 11
        if remainder != 10:
            return remainder
    return 0


def eik_check_digit(first_eight):
    """Check digit of a 9-digit EIK from its first eight digits."""
    return _check_digit([int(c) for c in first_eight], _WEIGHTS_9)


def is_valid_eik(value):
    """True for a well-formed 9- or 13-digit EIK with valid check digits."""
    eik = compact_eik(value)
    if not eik.isdigit() or len(eik) not in (9, 13):
        return False
    digits = [int(c) for c in eik]
    if _check_digit(digits[:8], _WEIGHTS_9) != digits[8]:
        return False
    if len(digits) == 13 and _check_digit(digits[8:12], _WEIGHTS_13) != digits[12]:
        return False
    return True
