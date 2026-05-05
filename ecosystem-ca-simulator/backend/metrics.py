"""
Metrics for the ecosystem simulation: spatial entropy, oscillation, stability.
Supports numpy grid (0=empty, 1=A, 2=B).
"""
import math
import numpy as np
from numpy.typing import NDArray
from typing import List, Tuple


def grid_counts_np(grid: NDArray[np.uint8]) -> Tuple[int, int]:
    """Return (prey_count, predator_count) for grid with 0/1/2."""
    prey = int(np.sum(grid == 1))
    predator = int(np.sum(grid == 2))
    return prey, predator


def spatial_entropy_np(grid: NDArray[np.uint8], window: int = 3) -> float:
    """
    Local entropy over sliding windows. Higher = more mixed.
    """
    R, C = grid.shape
    if window < 2 or R < window or C < window:
        return 0.0
    total_entropy = 0.0
    count = 0
    for i in range(R - window + 1):
        for j in range(C - window + 1):
            patch = grid[i : i + window, j : j + window]
            n = window * window
            hist = [
                np.sum(patch == 0),
                np.sum(patch == 1),
                np.sum(patch == 2),
            ]
            ent = 0.0
            for v in hist:
                if v > 0:
                    p = v / n
                    ent -= p * math.log2(p)
            total_entropy += ent
            count += 1
    return total_entropy / count if count else 0.0


def oscillation_period(
    history: List[Tuple[int, int]], min_period: int = 2, max_period: int = 200
) -> Tuple[float, bool]:
    """Estimate dominant oscillation period from (prey, predator) time series."""
    if len(history) < max_period * 2:
        return 0.0, False
    prey = [p for p, _ in history]
    n = len(prey)
    mean = sum(prey) / n
    var = sum((x - mean) ** 2 for x in prey) / n
    if var < 1e-10:
        return 0.0, False
    best_k = 0
    best_corr = -1.0
    for k in range(min_period, min(max_period, n // 2)):
        cov = sum((prey[i] - mean) * (prey[i - k] - mean) for i in range(k, n)) / (n - k)
        corr = cov / var
        if corr > best_corr:
            best_corr = corr
            best_k = k
    if best_corr < 0.3:
        return 0.0, False
    return float(best_k), True


def stability_indicator(
    history: List[Tuple[int, int]], window: int = 50
) -> float:
    """Stability: inverse of normalized variance in recent window. Higher = more stable."""
    if len(history) < window:
        return 0.5
    recent = history[-window:]
    total = [p + d for p, d in recent]
    mean_t = sum(total) / len(total)
    var_t = sum((x - mean_t) ** 2 for x in total) / len(total)
    if mean_t < 1e-6:
        return 0.0
    cv = math.sqrt(var_t) / mean_t
    return 1.0 / (1.0 + cv)
