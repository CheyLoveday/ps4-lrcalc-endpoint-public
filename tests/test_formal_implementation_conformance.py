"""Synthetic, exact-reference checks; no restricted rows or external retrieval."""
from copy import deepcopy
from fractions import Fraction as F
import math

import numpy as np
import pytest

from scripts.pipeline import beta_tails
from scripts.pipeline.fixed_boundary import fixed_boundary_p_vector, fixed_boundary_x
from scripts.heavy.failure_atlas_exact import binomial_pmf, probability, pi_boundary, plug_boundary_null, plug_boundary_x
from scripts.validators.root_certificates import (
    check_certificate, produce_bracket, candidate_error_bound, encode_rational, decode_rational,
)


ROOT_CASES = [(50, 2, 5000, 5000), (15, 2, 30, 300005), (199, 10, 100, 100),
              (1, 1000, 2, 10000), (1, np.nextafter(1.0, 2.0), 50, 100)]


def test_production_neutral_displacement_monotonicity_and_anchor():
    N1, N2, n, x = 100, 300, 40, 2
    pi = F(N1, N1+N2)
    assert pi_boundary(N1, N2) == float(pi)
    allocations = np.arange(n+1)
    neutral = plug_boundary_null(N1, N2, n, allocations)
    implemented = plug_boundary_x(x, N1, N2, n, allocations)
    for a, observed, target in zip(allocations, neutral, implemented):
        exact = F(N1-int(a), N1+N2-n)
        assert exact-pi == -(F(int(a))-n*pi)/(N1+N2-n)
        assert observed == pytest.approx(float(exact), abs=1e-15)
        expected = F(x*(N1-int(a)), x*(N1-int(a))+N2-n+int(a))
        assert target == pytest.approx(float(expected), abs=1e-15)
    assert np.all(np.diff(implemented) < 0)
    q = fixed_boundary_x(x, N1, N2, n)
    assert float(plug_boundary_x(x,N1,N2,n,np.array(n*q))) == pytest.approx(q, abs=1e-14)


@pytest.mark.parametrize('n,x,N1,N2', ROOT_CASES)
def test_current_root_has_exact_enclosure(n, x, N1, N2):
    cert = produce_bracket(F(n), F(x), F(N1), F(N2))
    assert check_certificate(cert)
    candidate = fixed_boundary_x(x, N1, N2, n)
    # Corroboration tolerance, not a proved global binary64 error bound.
    assert candidate_error_bound(cert, candidate) < F(1, 10**12)


@pytest.mark.parametrize('field,value', [('lo', F(0)), ('hi', F(1)), ('x', F(1)),
                                       ('n', F(0)), ('N1', F(0)), ('N2', F(-1)), ('n', F(200))])
def test_certificate_rejects_domain_and_endpoint_tampering(field, value):
    cert = produce_bracket(F(10), F(2), F(100), F(100))
    cert[field] = encode_rational(value)
    assert not check_certificate(cert)


def test_certificate_rejects_reversed_sign_and_order():
    cert = produce_bracket(F(10), F(2), F(100), F(100))
    swapped = deepcopy(cert)
    swapped['lo'], swapped['hi'] = swapped['hi'], swapped['lo']
    assert not check_certificate(swapped)
    for point in (F(1, 10), F(9, 10)):
        changed = deepcopy(cert)
        changed['lo'] = changed['hi'] = encode_rational(point)
        assert not check_certificate(changed)


@pytest.mark.parametrize('value', [0.5, True, {'numerator': '1', 'denominator': '0'},
    {'numerator': '2', 'denominator': '4'}, {'numerator': '-0', 'denominator': '1'},
    {'numerator': '01', 'denominator': '1'}, {'numerator': '1', 'denominator': '-2'},
    {'numerator': '9' * 1236, 'denominator': '1'}])
def test_certificate_rejects_noncanonical_and_unbounded_encoding(value):
    with pytest.raises(ValueError):
        decode_rational(value)


def test_exact_single_point_certificate_and_error_bound():
    # Q(1/2)=0 for n=1,x=2,N1=1,N2=3/2; all strict conditions hold.
    cert = produce_bracket(F(1), F(2), F(1), F(3, 2))
    assert cert['lo'] == cert['hi'] == encode_rational(F(1, 2))
    assert check_certificate(cert)
    assert candidate_error_bound(cert, 0.5) == 0


def test_root_exact_one_and_invalid_api_policy():
    assert fixed_boundary_x(1, 10, 30, 0) == 0.25
    assert math.isnan(float(fixed_boundary_p_vector(2, 10, 30, 0)))
    for args in [(0, 10, 30, 1), (2, -1, 30, 1), (math.inf, 10, 30, 1)]:
        assert math.isnan(float(fixed_boundary_p_vector(*args)))
        with pytest.raises(ValueError):
            fixed_boundary_x(*args)


def exact_weights(n, p):
    return [F(math.comb(n, k)) * p**k * (1-p)**(n-k) for k in range(n+1)]


@pytest.mark.parametrize('n', [0, 1, 2, 5, 12])
@pytest.mark.parametrize('p', [F(0), F(1, 8), F(1, 2), F(7, 8), F(1)])
def test_finite_weights_and_inclusive_tails(n, p):
    exact = exact_weights(n, p)
    assert sum(exact) == 1 and all(w >= 0 for w in exact)
    actual = binomial_pmf(n, float(p))
    np.testing.assert_allclose(actual, [float(w) for w in exact], atol=2e-14, rtol=2e-13)
    for k in range(n+1):
        assert probability(actual, np.arange(n+1) <= k) == pytest.approx(float(sum(exact[:k+1])), abs=2e-14)


@pytest.mark.parametrize('alpha,beta', [(1,1), (1,5), (5,1), (3,4), (7,6)])
@pytest.mark.parametrize('p', [F(0), F(1,8), F(1,2), F(7,8), F(1)])
def test_beta_binomial_identity_and_tail_inclusivity(alpha, beta, p):
    weights = exact_weights(alpha + beta - 1, p)
    expected = [sum(weights[:alpha]), sum(weights[alpha:])]
    result = beta_tails.beta_tail_logs(alpha, beta, float(p), float(p))
    assert not bool(result['unresolved'])
    for key, value in zip(('log_upper', 'log_lower'), expected):
        if value == 0:
            assert float(result[key]) == -math.inf
        else:
            assert float(result[key]) == pytest.approx(math.log(float(value)), abs=2e-12)


def test_underflow_fallback_rounding_and_undefined_ratio(monkeypatch):
    monkeypatch.setattr(beta_tails, 'betaincc', lambda a,b,p: np.zeros_like(p))
    monkeypatch.setattr(beta_tails, 'betainc', lambda a,b,p: np.zeros_like(p))
    tails = beta_tails.beta_tail_logs(3, 4, 0.5, 0.5)
    weights = exact_weights(6, F(1,2))
    assert float(tails['log_upper']) == pytest.approx(math.log(float(sum(weights[:3]))))
    assert float(tails['log_lower']) == pytest.approx(math.log(float(sum(weights[3:]))))
    assert beta_tails._integer_parameter(3 + 5e-11) == 3
    assert beta_tails._integer_parameter(3 + 2e-10) is None
    assert bool(beta_tails.beta_tail_logs(3.1, 4, 0.5, 0.5)['unresolved'])
    result = beta_tails.beta_log_lr(3, 4, 1.0, 0.0)
    assert bool(result['genuine_double_zero']) and math.isnan(float(result['log_lr']))
    assert math.isinf(float(beta_tails.exp_log_lr(10000)))


def test_posterior_parameters_use_n_plus_one_binomial_support():
    n, a = 5, 2
    tails = beta_tails.beta_tail_logs(a+1, n-a+1, 0.5, 0.5)
    correct = sum(exact_weights(n+1, F(1,2))[a+1:])
    wrong = sum(exact_weights(n, F(1,2))[a+1:])
    assert correct != wrong
    assert math.exp(float(tails['log_lower'])) == pytest.approx(float(correct))
