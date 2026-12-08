"""Amounts in words in Bulgarian.

num2words has no Bulgarian, so the numerals are spelled here. The words are
Bulgarian data by nature: they have no English source to translate from.

Rules implemented:

* gender agreement of 1 and 2 with the counted noun: "един лев",
  "една стотинка", "едно евро", "две евро";
* "и" (and) goes before the last component of every group of three digits
  ("двадесет и пет", "сто и пет"), and before the last group when that group
  is a single word ("хиляда и пет", but "хиляда двеста тридесет и четири");
* thousands are feminine ("две хиляди"), millions and billions masculine.
"""

ONES = {
    "m": {1: "един", 2: "два"},
    "f": {1: "една", 2: "две"},
    "n": {1: "едно", 2: "две"},
}
ONES_COMMON = {3: "три", 4: "четири", 5: "пет", 6: "шест", 7: "седем", 8: "осем", 9: "девет"}
TEENS = {
    10: "десет", 11: "единадесет", 12: "дванадесет", 13: "тринадесет", 14: "четиринадесет",
    15: "петнадесет", 16: "шестнадесет", 17: "седемнадесет", 18: "осемнадесет", 19: "деветнадесет",
}
TENS = {
    2: "двадесет", 3: "тридесет", 4: "четиридесет", 5: "петдесет",
    6: "шестдесет", 7: "седемдесет", 8: "осемдесет", 9: "деветдесет",
}
HUNDREDS = {
    1: "сто", 2: "двеста", 3: "триста", 4: "четиристотин", 5: "петстотин",
    6: "шестстотин", 7: "седемстотин", 8: "осемстотин", 9: "деветстотин",
}
ZERO = "нула"
MINUS = "минус"
AND = "и"
THOUSAND = ("хиляда", "хиляди")
MILLION = ("милион", "милиона")
BILLION = ("милиард", "милиарда")

# currency code -> (unit, unit plural, unit gender, subunit, subunit plural, subunit gender)
CURRENCY_WORDS = {
    "EUR": ("евро", "евро", "n", "евроцент", "евроцента", "m"),
    "BGN": ("лев", "лева", "m", "стотинка", "стотинки", "f"),
    "USD": ("щатски долар", "щатски долара", "m", "цент", "цента", "m"),
    "GBP": ("британска лира", "британски лири", "f", "пени", "пени", "n"),
    "CHF": ("швейцарски франк", "швейцарски франка", "m", "сантим", "сантима", "m"),
}


def _unit(n, gender):
    return ONES[gender].get(n) or ONES_COMMON[n]


def _three(n, gender):
    """Components of a number below 1000, without the conjunction."""
    parts = []
    hundreds, rest = divmod(n, 100)
    if hundreds:
        parts.append(HUNDREDS[hundreds])
    if 10 <= rest <= 19:
        parts.append(TEENS[rest])
    else:
        tens, units = divmod(rest, 10)
        if tens:
            parts.append(TENS[tens])
        if units:
            parts.append(_unit(units, gender))
    return parts


def _glue(parts):
    """Join the components of one group, with "и" before the last one."""
    if len(parts) > 1:
        return " ".join(parts[:-1]) + " " + AND + " " + parts[-1]
    return " ".join(parts)


def _scale_group(count, forms, gender):
    """One group with its scale word: "два милиона", "хиляда", "двадесет и една хиляди"."""
    singular, plural = forms
    if count == 1:
        # "хиляда" alone, but "един милион", "един милиард"
        if forms is THOUSAND:
            return singular, 1
        return _unit(1, gender) + " " + singular, 2
    parts = _three(count, gender)
    return _glue(parts) + " " + plural, len(parts) + 1


def bg_number_to_words(number, gender="m"):
    """An integer in Bulgarian words; gender ("m", "f", "n") of the counted noun."""
    number = int(number)
    if number == 0:
        return ZERO
    if number < 0:
        return MINUS + " " + bg_number_to_words(-number, gender)

    groups = []  # [(text, number of words)]
    billions, rest = divmod(number, 10 ** 9)
    millions, rest = divmod(rest, 10 ** 6)
    thousands, units = divmod(rest, 1000)
    if billions:
        groups.append(_scale_group(billions, BILLION, "m"))
    if millions:
        groups.append(_scale_group(millions, MILLION, "m"))
    if thousands:
        groups.append(_scale_group(thousands, THOUSAND, "f"))
    if units:
        parts = _three(units, gender)
        groups.append((_glue(parts), len(parts)))

    text = groups[0][0]
    last = len(groups) - 1
    for index, (group_text, words) in enumerate(groups[1:], start=1):
        # "хиляда и пет", "два милиона и сто", but "хиляда двеста тридесет и четири"
        joiner = " " + AND + " " if index == last and words == 1 else " "
        text += joiner + group_text
    return text


def bg_money_to_words(amount, unit="евро", unit_plural="евро", unit_gender="n",
                      subunit="евроцент", subunit_plural="евроцента", subunit_gender="m"):
    """1234.56 -> "хиляда двеста тридесет и четири евро и петдесет и шест евроцента"."""
    amount = round(float(amount), 2)
    sign = MINUS + " " if amount < 0 else ""
    cents_total = int(round(abs(amount) * 100))
    units, cents = divmod(cents_total, 100)
    text = sign + bg_number_to_words(units, unit_gender) + " " + (unit if units == 1 else unit_plural)
    if cents:
        text += " " + AND + " " + bg_number_to_words(cents, subunit_gender) + " " + (
            subunit if cents == 1 else subunit_plural)
    return text


def bg_amount_to_words(amount, currency_code="EUR"):
    """Amount in words for a currency code; unknown currencies use the code as the unit."""
    words = CURRENCY_WORDS.get(currency_code)
    if not words:
        words = (currency_code, currency_code, "m", "цент", "цента", "m")
    unit, unit_plural, unit_gender, subunit, subunit_plural, subunit_gender = words
    return bg_money_to_words(amount, unit, unit_plural, unit_gender, subunit, subunit_plural, subunit_gender)
