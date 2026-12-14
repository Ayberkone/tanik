"""Verification-error metrics for the TANIK evaluation harness.

Pure functions over genuine/impostor score lists, with no engine or image
dependencies, so the maths can be unit-tested on synthetic scores.

Conventions
-----------
* A *genuine* pair is two samples of the same eye/finger; an *impostor*
  pair is two samples of different eyes/fingers.
* ``higher_is_better`` states the engine's score direction. open-iris returns
  a fractional Hamming distance (lower = more similar, accept when
  ``score <= threshold``); SourceAFIS returns a similarity (higher = more
  similar, accept when ``score >= threshold``). Both rules accept *at* the
  threshold, which matches how ``tanik_inference`` routes decide.
* FAR = accepted impostors / impostor pairs. FRR = rejected genuines /
  genuine pairs. These are the pair-level FMR/FNMR of ISO/IEC 19795-1;
  failure-to-enrol is reported separately by the harness, not folded in here.

Confidence intervals
--------------------
Clopper & Pearson (1934), "The use of confidence or fiducial limits
illustrated in the case of the binomial", Biometrika 26(4). It is the exact
(conservative) binomial interval, computed here as Beta quantiles. When the
error count is zero the "rule of 3" (Jovanovic & Levy 1997, Am. Stat. 51(2);
recommended for biometrics in ISO/IEC 19795-1) gives the ~95 % upper bound
``3 / n``; both are reported so a reader sees the conservative bound.

Caveat stated once here so it is not lost: pairs built from the same
subjects are not independent, so a binomial interval over pairs is narrower
than the truth. ISO/IEC 19795-1 discusses this; the docs repeat it next to
every interval the harness publishes.
"""

from __future__ import annotations

import bisect
import math
from dataclasses import asdict, dataclass
from typing import Dict, List, Optional, Sequence, Tuple

# --------------------------------------------------------------------------
# Regularized incomplete beta + inverse (no scipy in the project venv)
# --------------------------------------------------------------------------


def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for I_x(a, b) (modified Lentz; Numerical Recipes 6.4)."""
    max_iter, eps, tiny = 500, 3e-16, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def betainc(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta function I_x(a, b) for a, b > 0."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    ln_front = (
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        + a * math.log(x) + b * math.log1p(-x)
    )
    front = math.exp(ln_front)
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1.0 - x) / b


def beta_ppf(q: float, a: float, b: float) -> float:
    """Inverse of I_x(a, b) in x, by bisection (monotone, 200 halvings)."""
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if betainc(a, b, mid) < q:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-15:
            break
    return 0.5 * (lo + hi)


def clopper_pearson(k: int, n: int, confidence: float = 0.95) -> Tuple[float, float]:
    """Exact two-sided binomial interval for ``k`` errors in ``n`` trials."""
    if n <= 0:
        raise ValueError("n must be positive")
    if not 0 <= k <= n:
        raise ValueError("k must be in [0, n]")
    alpha = 1.0 - confidence
    lower = 0.0 if k == 0 else beta_ppf(alpha / 2, k, n - k + 1)
    upper = 1.0 if k == n else beta_ppf(1 - alpha / 2, k + 1, n - k)
    return lower, upper


def rule_of_three(n: int) -> float:
    """~95 % upper bound on a rate when zero errors were seen in ``n`` trials."""
    if n <= 0:
        raise ValueError("n must be positive")
    return min(1.0, 3.0 / n)


# --------------------------------------------------------------------------
# Error rates
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Rate:
    """An observed error rate with its sample size and 95 % interval."""

    errors: int
    trials: int
    rate: float
    ci_low: float
    ci_high: float
    rule_of_three_upper: Optional[float]  # only set when errors == 0

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def make_rate(errors: int, trials: int, confidence: float = 0.95) -> Rate:
    lo, hi = clopper_pearson(errors, trials, confidence)
    return Rate(
        errors=errors,
        trials=trials,
        rate=errors / trials,
        ci_low=lo,
        ci_high=hi,
        rule_of_three_upper=rule_of_three(trials) if errors == 0 else None,
    )


def _accepts(score: float, threshold: float, higher_is_better: bool) -> bool:
    return score >= threshold if higher_is_better else score <= threshold


def _check(genuine: Sequence[float], impostor: Sequence[float]) -> None:
    if not genuine:
        raise ValueError("need at least one genuine score")
    if not impostor:
        raise ValueError("need at least one impostor score")


def far_frr_at(
    genuine: Sequence[float],
    impostor: Sequence[float],
    threshold: float,
    *,
    higher_is_better: bool,
    confidence: float = 0.95,
) -> Tuple[Rate, Rate]:
    """(FAR, FRR) at one threshold, each with a Clopper–Pearson interval."""
    _check(genuine, impostor)
    false_accepts = sum(1 for s in impostor if _accepts(s, threshold, higher_is_better))
    false_rejects = sum(1 for s in genuine if not _accepts(s, threshold, higher_is_better))
    return (
        make_rate(false_accepts, len(impostor), confidence),
        make_rate(false_rejects, len(genuine), confidence),
    )


def _candidate_thresholds(genuine: Sequence[float], impostor: Sequence[float]) -> List[float]:
    # Every observed score is a point where FAR or FRR can change; the error
    # curves are step functions, so checking only these is exhaustive.
    return sorted(set(genuine) | set(impostor))


def _curve(
    genuine: Sequence[float], impostor: Sequence[float], higher_is_better: bool
) -> List[Tuple[float, float, float]]:
    """[(threshold, far, frr)] over all candidate thresholds, O(N log N)."""
    g = sorted(genuine)
    i = sorted(impostor)
    ng, ni = len(g), len(i)
    out = []
    for t in _candidate_thresholds(genuine, impostor):
        if higher_is_better:
            fa = ni - bisect.bisect_left(i, t)  # impostors >= t
            fr = bisect.bisect_left(g, t)  # genuines < t
        else:
            fa = bisect.bisect_right(i, t)  # impostors <= t
            fr = ng - bisect.bisect_right(g, t)  # genuines > t
        out.append((t, fa / ni, fr / ng))
    return out


@dataclass(frozen=True)
class EER:
    """Equal error rate: the threshold where FAR and FRR are closest.

    On a finite set FAR and FRR rarely cross exactly; ``eer`` is the mean of
    the two at the threshold minimising ``|FAR - FRR|`` (the common
    convention, e.g. the FVC protocol reports the crossing interval).
    """

    eer: float
    threshold: float
    far: float
    frr: float

    def to_dict(self) -> Dict[str, float]:
        return asdict(self)


def eer(genuine: Sequence[float], impostor: Sequence[float], *, higher_is_better: bool) -> EER:
    _check(genuine, impostor)
    best = min(
        _curve(genuine, impostor, higher_is_better),
        key=lambda row: (abs(row[1] - row[2]), row[1] + row[2]),
    )
    t, far, frr = best
    return EER(eer=(far + frr) / 2, threshold=t, far=far, frr=frr)


def far_at_frr(
    genuine: Sequence[float],
    impostor: Sequence[float],
    target_frr: float,
    *,
    higher_is_better: bool,
) -> Dict[str, float]:
    """Lowest FAR achievable while FRR <= ``target_frr``.

    Returns ``{"target_frr", "threshold", "far", "frr"}``. If no threshold
    meets the target the most permissive threshold is used (FRR = 0 is
    always reachable by accepting everything).
    """
    _check(genuine, impostor)
    ok = [row for row in _curve(genuine, impostor, higher_is_better) if row[2] <= target_frr]
    t, far, frr = min(ok, key=lambda row: (row[1], row[2]))
    return {"target_frr": target_frr, "threshold": t, "far": far, "frr": frr}


def summarize(
    genuine: Sequence[float],
    impostor: Sequence[float],
    *,
    higher_is_better: bool,
    threshold: float,
    frr_points: Sequence[float] = (0.01, 0.05, 0.10),
    confidence: float = 0.95,
) -> Dict[str, object]:
    """Everything the docs need for one modality, as a JSON-ready dict."""
    far, frr = far_frr_at(
        genuine, impostor, threshold, higher_is_better=higher_is_better, confidence=confidence
    )
    e = eer(genuine, impostor, higher_is_better=higher_is_better)
    return {
        "genuine_pairs": len(genuine),
        "impostor_pairs": len(impostor),
        "higher_is_better": higher_is_better,
        "confidence": confidence,
        "at_threshold": {"threshold": threshold, "far": far.to_dict(), "frr": frr.to_dict()},
        "eer": e.to_dict(),
        "far_at_frr": [
            far_at_frr(genuine, impostor, p, higher_is_better=higher_is_better) for p in frr_points
        ],
    }
