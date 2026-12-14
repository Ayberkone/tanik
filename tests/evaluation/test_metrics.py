"""Metric maths on synthetic scores — no images, no engines."""

import math

import pytest

from metrics import (
    beta_ppf,
    betainc,
    clopper_pearson,
    eer,
    far_at_frr,
    far_frr_at,
    make_rate,
    rule_of_three,
    summarize,
)

# ---------------------------------------------------------------- beta maths


def test_betainc_closed_forms():
    assert betainc(2, 2, 0.5) == pytest.approx(0.5, abs=1e-12)
    # I_x(1, b) = 1 - (1 - x)^b ; I_x(a, 1) = x^a
    assert betainc(1, 7, 0.2) == pytest.approx(1 - 0.8**7, abs=1e-12)
    assert betainc(3, 1, 0.4) == pytest.approx(0.4**3, abs=1e-12)
    assert betainc(5, 5, 0.0) == 0.0 and betainc(5, 5, 1.0) == 1.0


def test_beta_ppf_inverts_betainc():
    for a, b, q in [(1, 10, 0.025), (3, 8, 0.5), (50, 2000, 0.975)]:
        assert betainc(a, b, beta_ppf(q, a, b)) == pytest.approx(q, abs=1e-9)


# ---------------------------------------------------------- Clopper–Pearson
# Reference values: R `binom.test(k, n)$conf.int` / scipy
# `binomtest(k, n).proportion_ci(method="exact")`.


@pytest.mark.parametrize(
    "k,n,lo,hi",
    [
        (1, 10, 0.002529, 0.445016),
        (5, 10, 0.187086, 0.812914),
        (0, 10, 0.0, 0.308497),
        (10, 10, 0.691503, 1.0),
        (3, 1000, 0.000619, 0.008742),
    ],
)
def test_clopper_pearson_reference_values(k, n, lo, hi):
    got_lo, got_hi = clopper_pearson(k, n)
    assert got_lo == pytest.approx(lo, abs=2e-6)
    assert got_hi == pytest.approx(hi, abs=2e-6)


def test_clopper_pearson_zero_errors_closed_form_large_n():
    n = 100_000
    _, hi = clopper_pearson(0, n)
    assert hi == pytest.approx(1 - 0.025 ** (1 / n), rel=1e-6)
    # rule of 3 is the familiar approximation of the one-sided 95 % bound
    assert rule_of_three(n) == pytest.approx(3e-5)


def test_clopper_pearson_rejects_bad_input():
    with pytest.raises(ValueError):
        clopper_pearson(1, 0)
    with pytest.raises(ValueError):
        clopper_pearson(11, 10)


def test_make_rate_sets_rule_of_three_only_when_zero_errors():
    assert make_rate(0, 300).rule_of_three_upper == pytest.approx(0.01)
    r = make_rate(2, 300)
    assert r.rule_of_three_upper is None
    assert r.rate == pytest.approx(2 / 300)
    assert r.ci_low < r.rate < r.ci_high


# ------------------------------------------------------------- FAR / FRR


def test_far_frr_distance_scores_accept_at_threshold():
    # Hamming-distance-like: lower is better, accept when score <= t.
    genuine = [0.10, 0.20, 0.30, 0.40]  # 0.40 rejected at t=0.37
    impostor = [0.37, 0.45, 0.48, 0.50]  # 0.37 accepted (tie accepts)
    far, frr = far_frr_at(genuine, impostor, 0.37, higher_is_better=False)
    assert (far.errors, far.trials) == (1, 4)
    assert (frr.errors, frr.trials) == (1, 4)


def test_far_frr_similarity_scores():
    # SourceAFIS-like: higher is better, accept when score >= t.
    genuine = [120.0, 80.0, 41.0, 39.0]  # 39 rejected at t=40
    impostor = [5.0, 12.0, 40.0]  # 40 accepted (tie accepts)
    far, frr = far_frr_at(genuine, impostor, 40.0, higher_is_better=True)
    assert (far.errors, frr.errors) == (1, 1)


def test_far_frr_needs_both_classes():
    with pytest.raises(ValueError):
        far_frr_at([], [0.5], 0.3, higher_is_better=False)
    with pytest.raises(ValueError):
        far_frr_at([0.1], [], 0.3, higher_is_better=False)


# ------------------------------------------------------------------- EER


def test_eer_perfectly_separated_is_zero():
    e = eer([0.1, 0.2, 0.25], [0.4, 0.45, 0.5], higher_is_better=False)
    assert e.eer == 0.0 and e.far == 0.0 and e.frr == 0.0
    assert 0.25 <= e.threshold < 0.4


def test_eer_exact_crossing():
    # 10 genuine, 10 impostor, overlapping so that at t=0.35 exactly
    # 2 genuines are rejected and 2 impostors accepted -> EER = 0.2.
    genuine = [0.10, 0.12, 0.15, 0.18, 0.20, 0.22, 0.25, 0.30, 0.38, 0.40]
    impostor = [0.33, 0.35, 0.41, 0.42, 0.44, 0.45, 0.46, 0.47, 0.48, 0.50]
    e = eer(genuine, impostor, higher_is_better=False)
    assert e.eer == pytest.approx(0.2)
    assert e.far == pytest.approx(0.2) and e.frr == pytest.approx(0.2)


def test_eer_direction_invariant():
    genuine = [0.10, 0.20, 0.30, 0.38, 0.40]
    impostor = [0.33, 0.41, 0.45, 0.48, 0.50]
    as_distance = eer(genuine, impostor, higher_is_better=False)
    as_similarity = eer([-s for s in genuine], [-s for s in impostor], higher_is_better=True)
    assert as_distance.eer == pytest.approx(as_similarity.eer)
    assert as_distance.threshold == pytest.approx(-as_similarity.threshold)


# ------------------------------------------------------------ FAR @ FRR


def test_far_at_frr_picks_lowest_far_meeting_target():
    genuine = [0.10, 0.20, 0.30, 0.40]
    impostor = [0.25, 0.35, 0.45, 0.50]
    # FRR <= 0.25 allows rejecting one genuine (0.40) -> t = 0.30 -> FAR 1/4.
    r = far_at_frr(genuine, impostor, 0.25, higher_is_better=False)
    assert r["frr"] <= 0.25
    assert r["far"] == pytest.approx(0.25)
    assert r["threshold"] == pytest.approx(0.30)
    # FRR <= 0 forces accepting every genuine -> t = 0.40 -> FAR 2/4.
    r0 = far_at_frr(genuine, impostor, 0.0, higher_is_better=False)
    assert r0["frr"] == 0.0 and r0["far"] == pytest.approx(0.5)


# -------------------------------------------------------------- summarize


def test_summarize_is_json_ready_and_consistent():
    import json

    genuine = [0.1 + 0.01 * i for i in range(30)]
    impostor = [0.35 + 0.005 * i for i in range(60)]
    s = summarize(genuine, impostor, higher_is_better=False, threshold=0.37)
    json.dumps(s)  # must serialise
    assert s["genuine_pairs"] == 30 and s["impostor_pairs"] == 60
    far = s["at_threshold"]["far"]
    assert far["trials"] == 60 and 0 <= far["ci_low"] <= far["rate"] <= far["ci_high"] <= 1
    assert [p["target_frr"] for p in s["far_at_frr"]] == [0.01, 0.05, 0.10]
    assert not math.isnan(s["eer"]["eer"])
