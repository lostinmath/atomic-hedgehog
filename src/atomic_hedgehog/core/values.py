"""Deterministic numeric normalization — verbatim quantity strings to comparable floats.

Nothing downstream can compare magnitudes while values live as author strings
("7.97 billion", "62,273", "115.8M"): scale words, thousands separators, and a
table's globally-stated scale each shift a number by orders of magnitude. This
module reduces a verbatim value to one float in base units, entirely by code —
the model never converts — and resolves the currency the unit names.

The scale precedence encodes the x1000 guard: a value's OWN scale word wins,
then a scale stated in the verbatim unit ("USD million"), and only when the
value carries neither does the chunk's stated table scale ("in thousands",
stamped as `unit_scale` context by the typing pass) apply — so a value that
already says "million" is never multiplied again by its table's header. A
value that does not reduce to a single number (a range, a list) yields None
for the caller to record as a gap, never a guess.
"""

from __future__ import annotations

import re

_SCALE_FACTORS: dict[str, float] = {
    "k": 1e3,
    "thousand": 1e3,
    "thousands": 1e3,
    "m": 1e6,
    "mn": 1e6,
    "million": 1e6,
    "millions": 1e6,
    "b": 1e9,
    "bn": 1e9,
    "billion": 1e9,
    "billions": 1e9,
}

CURRENCY_SURFACES: dict[str, str] = {
    "$": "USD",
    "us$": "USD",
    "usd": "USD",
    "dollar": "USD",
    "dollars": "USD",
    "€": "EUR",
    "eur": "EUR",
    "euro": "EUR",
    "euros": "EUR",
    "£": "GBP",
    "gbp": "GBP",
    "chf": "CHF",
    "jpy": "JPY",
    "pln": "PLN",
    "zł": "PLN",
}
"""Verbatim currency surface → ISO 4217 code; the money half UCUM never carries —
compute-cost and grant-size claims state currencies as symbols and free words."""

_VALUE_RE = re.compile(
    r"^\s*[$€£]?\s*"
    r"(?P<number>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"\s*(?P<scale>[Tt]housands?|[Mm]illions?|[Bb]illions?|[KkMB]|[MmBb]n)?"
    r"\s*%?\s*$"
)
"""Single-letter scale suffixes are case-restricted: `M`/`B` are financial
shorthand, while lowercase `m`/`b` would collide with metres and similar unit
letters, so only the unambiguous forms scale. A trailing `%` is permitted and
carries no scale — percent lives in the unit."""


_DOT_THOUSANDS_RE = re.compile(r"^\d{1,3}\.\d{3}$")


def parse_value(value: str) -> tuple[float, float | None] | None:
    """The verbatim value as (number, its own scale factor or None); None if not one number.

    A trailing currency word the extractor echoed into the value ("22,550 USD")
    is stripped before matching — the currency belongs to the unit. A bare
    "1.000"-shaped number is REJECTED as ambiguous: under the EU convention it
    means one thousand, under the US convention one — parsing it as 1.0 is the
    dangerous half of the ambiguity, so it becomes a gap, never a guess.
    """
    tokens = value.split()
    if tokens and tokens[-1].lower().strip("().,") in CURRENCY_SURFACES:
        value = " ".join(tokens[:-1])
    match = _VALUE_RE.match(value)
    if match is None:
        return None
    raw_number = match.group("number")
    if _DOT_THOUSANDS_RE.match(raw_number):
        return None
    number = float(raw_number.replace(",", ""))
    scale_word = match.group("scale")
    factor = _SCALE_FACTORS[scale_word.lower()] if scale_word else None
    return number, factor


def parse_unit(unit_verbatim: str | None) -> tuple[str | None, float | None, tuple[str, ...]]:
    """(ISO currency, scale factor, residual tokens) stated in the verbatim unit.

    Only the head — everything before the first "per" or "/" — may contribute
    the currency and scale: a scale word in the denominator ("USD per million
    doses") describes the denominator, never the magnitude. Residual tokens are
    whatever the head and tail state beyond currency and scale; a non-empty
    residual marks a compound unit whose meaning (per unit, per year) is NOT
    captured by the parse, so the caller must keep that loss visible.
    """
    if not unit_verbatim:
        return None, None, ()
    normalized = unit_verbatim.replace("/", " per ")
    tokens = [token.lower().strip("().,") for token in normalized.split()]
    tokens = [token for token in tokens if token]
    head = tokens[: tokens.index("per")] if "per" in tokens else tokens
    tail = tokens[len(head) :]
    currency: str | None = None
    factor: float | None = None
    residual: list[str] = []
    for token in head:
        if currency is None and token in CURRENCY_SURFACES:
            currency = CURRENCY_SURFACES[token]
        elif factor is None and token in _SCALE_FACTORS and token not in ("k", "m", "b"):
            factor = _SCALE_FACTORS[token]
        else:
            residual.append(token)
    return currency, factor, (*residual, *tail)


def scale_from_note(unit_scale: str | None) -> float | None:
    """The factor a stated table scale implies ("in thousands" → 1e3), or None."""
    if not unit_scale:
        return None
    for token in unit_scale.lower().split():
        stripped = token.strip("().,")
        if stripped in ("thousands", "millions", "billions", "thousand", "million", "billion"):
            return _SCALE_FACTORS[stripped]
    return None


def normalize_value(
    value: str, unit_verbatim: str | None, unit_scale: str | None
) -> float | None:
    """The value in base units under the scale precedence, or None when unparseable.

    A stamped table scale applies ONLY to money values (the unit resolves to a
    currency): an "in thousands" financial table can still carry count, duration,
    or percent columns, and scaling those would silently corrupt them.
    """
    parsed = parse_value(value)
    if parsed is None:
        return None
    number, own_factor = parsed
    currency, unit_factor, _ = parse_unit(unit_verbatim)
    note_factor = scale_from_note(unit_scale) if currency is not None else None
    factor = own_factor or unit_factor or note_factor or 1.0
    return number * factor


_RANGE_SPLIT = re.compile("\\s*(?:-|\u2013|\u2014|\\bto\\b)\\s*")


def parse_first_value(text: str) -> tuple[float, float | None] | None:
    """`parse_value` of the first segment of a range ("$1.35M-$2.05M" → the low end).

    Rendered cells legitimately carry ranges; scoring and charting target the
    stated low end, explicitly — never a fragment of a longer expression. A text
    whose first range segment does not parse yields None.
    """
    parsed = parse_value(text)
    if parsed is not None:
        return parsed
    head = _RANGE_SPLIT.split(text.strip(), maxsplit=1)[0]
    if head == text.strip():
        return None
    return parse_value(head)


_DIGIT_RUN = re.compile(r"\d[\d,.]*")


def digit_runs(text: str) -> list[str]:
    """Each maximal digit run of a text, with in-number punctuation stripped.

    "trained on 115.8M tokens in 2025" → ["1158", "2025"]. The run is the
    grounding unit: two separate numbers never merge, so a claimed value can
    only be supported by ONE number the text actually states — never by digits
    assembled across unrelated figures.
    """
    return ["".join(ch for ch in run if ch.isdigit()) for run in _DIGIT_RUN.findall(text)]


def run_grounded(needed: str, runs: list[str]) -> bool:
    """Whether one claimed digit run is stated by some run of the source.

    Equality, or the source run extending the claim with trailing digits only
    (prefix) — so "115.8" grounds against a source's "115.80", but "23.45"
    never passes off a source's separate "...2023 ... 45..." and "15" never
    hides inside "115.8".
    """
    return bool(needed) and any(run == needed or run.startswith(needed) for run in runs)


def value_digits_grounded(value: str, quote: str) -> bool:
    """Whether every digit run of a value is stated whole by the quote.

    The deterministic numeric grounding both the synthesize gate and the verify
    gate apply: runs are compared whole, never as substrings of concatenated
    digits. A value with no digits passes trivially — numeric grounding has
    nothing to say about it, and the caller's own text checks decide.
    """
    needed = digit_runs(value)
    if not needed:
        return True
    available = digit_runs(quote)
    return all(run_grounded(run, available) for run in needed)
