"""Small exact root-bracket checker; a producer is deliberately untrusted.

The conjunction matches RootCertificate.lean. Python execution is corroborated
by finite Lean fixtures, not formally proved equivalent for every JSON input.
No data acquisition or pipeline work is performed by this module.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import re

FIELDS = ('n', 'x', 'N1', 'N2', 'lo', 'hi')
MAX_BITS = 4096
MAX_BYTES = 32768


def decode_rational(value: object) -> Fraction:
    if not isinstance(value, dict) or set(value) != {'numerator', 'denominator'}:
        raise ValueError('rational requires numerator and denominator strings')
    numerator, denominator = value['numerator'], value['denominator']
    for text in (numerator, denominator):
        if not isinstance(text, str) or len(text) > 1235 or not re.fullmatch(r'-?(0|[1-9][0-9]*)', text):
            raise ValueError('invalid bounded canonical integer')
    a, b = int(numerator), int(denominator)
    if max(abs(a).bit_length(), abs(b).bit_length()) > MAX_BITS or b <= 0:
        raise ValueError('invalid size or denominator')
    result = Fraction(a, b)
    if str(result.numerator) != numerator or str(result.denominator) != denominator:
        raise ValueError('noncanonical rational')
    return result


def encode_rational(value: Fraction) -> dict[str, str]:
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}


def quadratic(n: Fraction, x: Fraction, N1: Fraction, N2: Fraction, p: Fraction) -> Fraction:
    return n * (x - 1) * p**2 - (x * (N1 + n) + N2 - n) * p + x * N1


def condition(n: Fraction, x: Fraction, N1: Fraction, N2: Fraction, lo: Fraction, hi: Fraction) -> bool:
    return (x > 1 and n > 0 and N1 > 0 and N2 > 0 and N1 + N2 - n > 0
            and 0 < lo <= hi < 1 and quadratic(n, x, N1, N2, lo) >= 0
            and quadratic(n, x, N1, N2, hi) <= 0)


def check_certificate(certificate: object) -> bool:
    if not isinstance(certificate, dict) or set(certificate) != {'schema_id', *FIELDS}:
        raise ValueError('unexpected certificate fields')
    if certificate['schema_id'] != 'ps4lr_exact_root_bracket_v1':
        raise ValueError('unsupported certificate schema')
    values = {key: decode_rational(certificate[key]) for key in FIELDS}
    return condition(**values)


def produce_bracket(n: Fraction, x: Fraction, N1: Fraction, N2: Fraction, *, steps: int = 80) -> dict:
    """Bounded bisection proposal; acceptance must still be checked separately."""
    if not 1 <= steps <= 256 or not (n > 0 and x > 1 and N1 > 0 and N2 > 0 and N1 + N2 > n):
        raise ValueError('producer domain or work bound')
    lo, hi = Fraction(0), Fraction(1)
    for _ in range(steps):
        mid = (lo + hi) / 2
        value = quadratic(n, x, N1, N2, mid)
        if value == 0:
            lo = hi = mid
            break
        if value > 0:
            lo = mid
        else:
            hi = mid
    values = dict(n=n, x=x, N1=N1, N2=N2, lo=lo, hi=hi)
    return {'schema_id': 'ps4lr_exact_root_bracket_v1', **{key: encode_rational(value) for key, value in values.items()}}


def candidate_error_bound(certificate: dict, candidate: float) -> Fraction:
    """Exact distance bound to every point in an accepted bracket, including its root."""
    if not check_certificate(certificate) or not math.isfinite(candidate):
        raise ValueError('accepted certificate and finite candidate required')
    c = Fraction.from_float(candidate)
    return max(abs(c - decode_rational(certificate['lo'])), abs(c - decode_rational(certificate['hi'])))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('certificate', type=Path)
    args = parser.parse_args()
    with args.certificate.open('rb') as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise SystemExit('certificate exceeds size bound')
    accepted = check_certificate(json.loads(data))
    print(json.dumps({'accepted': accepted, 'scope': 'exact rational root bracket; Python conformance tested'}))
    if not accepted:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
