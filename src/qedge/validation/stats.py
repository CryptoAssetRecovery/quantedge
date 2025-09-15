from __future__ import annotations

import math
from typing import Iterable, List, Tuple


def _to_float_list(x: Iterable[float]) -> List[float]:
    return [float(v) for v in x]


def mean_std(x: Iterable[float]) -> Tuple[float, float]:
    xs = _to_float_list(x)
    n = len(xs)
    if n == 0:
        return 0.0, float("nan")
    mu = sum(xs) / n
    var = 0.0
    for v in xs:
        var += (v - mu) * (v - mu)
    var /= max(1, n)
    return mu, math.sqrt(var)


def skew_kurtosis(x: Iterable[float]) -> Tuple[float, float]:
    xs = _to_float_list(x)
    n = len(xs)
    if n == 0:
        return 0.0, 3.0
    mu, sd = mean_std(xs)
    if not (sd > 0 and math.isfinite(sd)):
        return 0.0, 3.0
    m3 = sum(((v - mu) / sd) ** 3 for v in xs) / n
    m4 = sum(((v - mu) / sd) ** 4 for v in xs) / n
    # Return conventional skewness and kurtosis (not excess)
    return float(m3), float(m4)


def sharpe_ratio(x: Iterable[float]) -> float:
    mu, sd = mean_std(x)
    if not (sd > 0 and math.isfinite(sd)):
        return 0.0
    return float(mu / sd)


def _phi(z: float) -> float:
    # Standard normal CDF via erf
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def psr_probability(
    x: Iterable[float],
    sr0: float = 0.0,
    n_trials: int = 1,
) -> float:
    """Probabilistic Sharpe Ratio (approx) as a proxy for DSR.

    Returns the probability that the true Sharpe is greater than `sr0`, using
    skewness/kurtosis adjustment (per Bailey & López de Prado, 2012/2014).

    Multiple-testing deflation is not applied beyond `sr0` thresholding (the
    `n_trials` parameter is accepted for API stability but not used directly).
    """
    xs = _to_float_list(x)
    n = len(xs)
    if n <= 1:
        return 0.0
    sr = sharpe_ratio(xs)
    g1, g2 = skew_kurtosis(xs)
    n_eff = float(max(1, n - 1))
    denom = math.sqrt(max(1e-12, 1.0 - g1 * sr + 0.25 * (g2 - 1.0) * sr * sr))
    z = (sr - sr0) * math.sqrt(n_eff) / denom
    # Probability the Sharpe exceeds sr0
    p = _phi(z)
    return float(min(1.0, max(0.0, p)))


def circular_block_bootstrap_indices(n: int, block_size: int, reps: int, *, seed: int | None = None) -> List[List[int]]:
    if n <= 0 or block_size <= 0 or reps <= 0:
        return []
    rng = _rng(seed)
    out: List[List[int]] = []
    blocks_needed = math.ceil(n / block_size)
    for _ in range(reps):
        idxs: List[int] = []
        for _b in range(blocks_needed):
            start = rng.randrange(0, n)
            for j in range(block_size):
                idxs.append((start + j) % n)
                if len(idxs) >= n:
                    break
            if len(idxs) >= n:
                break
        out.append(idxs[:n])
    return out


def _rng(seed: int | None):
    class _RNG:
        def __init__(self, s: int | None):
            self._s = int(s if s is not None else 0)

        def randrange(self, a: int, b: int | None = None) -> int:
            # xorshift32 for determinism, not crypto
            self._s ^= (self._s << 13) & 0xFFFFFFFF
            self._s ^= (self._s >> 17) & 0xFFFFFFFF
            self._s ^= (self._s << 5) & 0xFFFFFFFF
            val = self._s & 0x7FFFFFFF
            if b is None:
                return val % a
            return a + (val % (b - a))

    return _RNG(seed)


def spa_p_value(
    x: Iterable[float],
    baseline: Iterable[float] | None = None,
    *,
    reps: int = 200,
    block_size: int = 8,
    seed: int = 42,
) -> float:
    """SPA/Reality-check style one-sided p-value via circular block bootstrap.

    Tests whether the mean of return differences d_t = x_t - baseline_t is > 0.
    """
    xs = _to_float_list(x)
    n = len(xs)
    if n == 0:
        return 1.0
    if baseline is None:
        bs = [0.0] * n
    else:
        bb = _to_float_list(baseline)
        if len(bb) != n:
            # align by truncation to the shorter length
            m = min(n, len(bb))
            xs = xs[:m]
            bb = bb[:m]
            n = m
        bs = bb
    d = [xs[i] - bs[i] for i in range(n)]
    mu_obs = sum(d) / n
    idx_sets = circular_block_bootstrap_indices(n, max(1, int(block_size)), max(1, int(reps)), seed=seed)
    count = 1  # add-one smoothing
    for idx in idx_sets:
        mu_b = sum(d[j] for j in idx) / n
        # One-sided: Pr(mu_b >= mu_obs). Use strict '>' to avoid degenerate
        # p=1.0 when series is constant and identical under resampling.
        if mu_b > mu_obs:
            count += 1
    p = count / float(len(idx_sets) + 1)
    return float(min(1.0, max(0.0, p)))


def dm_p_value(
    losses_a: Iterable[float],
    losses_b: Iterable[float],
    *,
    lag: int | None = None,
) -> float:
    """Diebold–Mariano two-sided p-value on loss differential.

    losses_a/b are comparable loss series; smaller is better. H0: E[d]=0 for d=la-lb.
    """
    la = _to_float_list(losses_a)
    lb = _to_float_list(losses_b)
    n = min(len(la), len(lb))
    if n == 0:
        return 1.0
    la = la[:n]
    lb = lb[:n]
    d = [la[i] - lb[i] for i in range(n)]
    dbar = sum(d) / n
    # Newey-West variance estimator
    L = int(n ** (1 / 3)) if lag is None else int(max(0, lag))
    # autocovariances
    def _acov(k: int) -> float:
        s = 0.0
        for t in range(k, n):
            s += (d[t] - dbar) * (d[t - k] - dbar)
        return s / n

    gamma0 = _acov(0)
    var_hat = gamma0
    for k in range(1, L + 1):
        w = 1.0 - k / (L + 1.0)
        gk = _acov(k)
        var_hat += 2.0 * w * gk
    # Handle degenerate variance: if no variability but mean diff non-zero,
    # the statistic tends to infinity (reject H0 strongly). If both zero,
    # return a neutral p-value.
    if not math.isfinite(var_hat) or var_hat <= 0:
        return 1.0 if abs(dbar) < 1e-12 else 0.0
    stat = dbar / math.sqrt(var_hat / n)
    # two-sided
    p = 2.0 * (1.0 - _phi(abs(stat)))
    return float(min(1.0, max(0.0, p)))


__all__ = [
    "mean_std",
    "skew_kurtosis",
    "sharpe_ratio",
    "psr_probability",
    "spa_p_value",
    "dm_p_value",
    "circular_block_bootstrap_indices",
]
