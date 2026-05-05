"""
Simulation engine: 2D grid (numpy), timestep updates, population history.
Grid: 0=empty, 1=Species A, 2=Species B.

This version keeps the original local rules, but adds a simple global
controller that nudges the system toward prey ≥ `TARGET_PREY_PER_PREDATOR`
times the predator population using *probabilistic* extra mortality
when predators are overabundant (rather than hard removal).
"""
import copy
import threading
import numpy as np
from numpy.typing import NDArray
from typing import List, Tuple, Optional

from rules import apply_timestep, EMPTY, A, B
from metrics import (
    grid_counts_np,
    spatial_entropy_np,
    oscillation_period,
    stability_indicator,
)

TARGET_PREY_PER_PREDATOR = 10  # prey must be ≥ 10× predators


def _enforce_prey_dominance(
    grid: NDArray[np.uint8],
    b_starvation: NDArray[np.int32],
    b_energy: NDArray[np.float64],
    history: List[Tuple[int, int]],
) -> None:
    """
    Soft global constraint: if predators are too many relative to prey,
    add an *extra* mortality probability to predators:

        p_extra_death = max(0, Q - P/10) / Q

    where P = total prey, Q = total predators.

    This means:
      - When Q <= P/10, p_extra_death = 0 (no extra deaths).
      - When Q > P/10, predators die with higher probability, pushing
        the ratio back toward P ≈ 10×Q, but without sudden hard culls.
    """
    prey, pred = grid_counts_np(grid)
    if pred <= 0 or prey <= 0:
        return

    # Compute base extra death probability when Q > P/10
    P = float(prey)
    Q = float(pred)
    max_allowed = P / float(TARGET_PREY_PER_PREDATOR)
    if Q <= max_allowed:
        return
    p_extra = max(0.0, (Q - max_allowed) / Q)  # in (0, 1]

    # ----- Adaptive gain control -----
    # Use recent variance of the prey:predator ratio to modulate strength.
    # When oscillations grow (high variance) -> stronger regulation.
    # When system is stable (low variance) -> weaker regulation.
    k0 = 1.0   # base gain
    lam = 0.8  # sensitivity to variance
    window = 50
    if len(history) >= 2:
        recent = history[-min(window, len(history)) :]
        ratios = []
        for p, q in recent:
            if q > 0:
                ratios.append(p / q)
        if len(ratios) >= 2:
            arr = np.array(ratios, dtype=float)
            mean_r = float(arr.mean())
            std_r = float(arr.std())
            sigma = std_r / (mean_r + 1e-6)  # coefficient of variation
            k_t = k0 + lam * sigma
            k_t = max(0.5, min(2.5, k_t))   # clamp adaptive gain
            p_extra *= k_t

    p_extra = max(0.0, min(1.0, p_extra))

    rng = np.random.default_rng()
    death_roll = rng.random(size=grid.shape)
    kill_mask = (grid == B) & (death_roll < p_extra)
    if not np.any(kill_mask):
        return
    grid[kill_mask] = EMPTY
    b_starvation[kill_mask] = 0
    b_energy[kill_mask] = 0.0


class SimulationEngine:
    def __init__(
        self,
        rows: int = 60,
        cols: int = 80,
        initial_prey_ratio: float = 0.20,
        initial_predator_ratio: float = 0.02,
        seed: Optional[int] = None,
        collapse: bool = False,
    ):
        self.rows = rows
        self.cols = cols
        self._seed = seed
        self._collapse = collapse  # True = no APRA, collapse params (prey → 0)
        self._grid: NDArray[np.uint8] = np.zeros((0, 0), dtype=np.uint8)
        self._b_starvation: NDArray[np.int32] = np.zeros((0, 0), dtype=np.int32)
        self._b_energy: NDArray[np.float64] = np.zeros((0, 0), dtype=np.float64)
        self._step = 0
        self._history: List[Tuple[int, int]] = []
        self._lock = threading.Lock()
        self._running = False
        self._reset(
            initial_prey_ratio=initial_prey_ratio,
            initial_predator_ratio=initial_predator_ratio,
            seed=seed,
        )

    def _reset(
        self,
        initial_prey_ratio: float = 0.20,
        initial_predator_ratio: float = 0.02,
        seed: Optional[int] = None,
    ) -> None:
        rng = np.random.default_rng(seed)
        self._grid = np.zeros((self.rows, self.cols), dtype=np.uint8)
        self._b_starvation = np.zeros((self.rows, self.cols), dtype=np.int32)
        self._b_energy = np.zeros((self.rows, self.cols), dtype=np.float64)

        n = self.rows * self.cols
        positions = np.arange(n, dtype=np.int32)
        rng.shuffle(positions)
        n_prey = int(n * initial_prey_ratio)
        n_pred = int(n * initial_predator_ratio)
        for k in range(n):
            i = positions[k] // self.cols
            j = positions[k] % self.cols
            if k < n_prey:
                self._grid[i, j] = A
            elif k < n_prey + n_pred:
                self._grid[i, j] = B
                self._b_energy[i, j] = 0.6
        self._step = 0
        prey, pred = grid_counts_np(self._grid)
        self._history = [(int(prey), int(pred))]

    def reset(
        self,
        initial_prey_ratio: float = 0.15,
        initial_predator_ratio: float = 0.05,
        seed: Optional[int] = None,
    ) -> None:
        with self._lock:
            self._reset(
                initial_prey_ratio=initial_prey_ratio,
                initial_predator_ratio=initial_predator_ratio,
                seed=seed or self._seed,
            )

    def step(self) -> None:
        with self._lock:
            self._grid, self._b_starvation, self._b_energy = apply_timestep(
                self._grid,
                self._b_starvation,
                self._b_energy,
                seed=self._seed,
                collapse=self._collapse,
            )
            self._step += 1
            prey, pred = grid_counts_np(self._grid)
            if self._collapse:
                # No APRA; collapse params → prey go to 0
                self._history.append((int(prey), int(pred)))
            else:
                _enforce_prey_dominance(self._grid, self._b_starvation, self._b_energy, self._history)
                prey, pred = grid_counts_np(self._grid)
                self._history.append((int(prey), int(pred)))

    @property
    def running(self) -> bool:
        return self._running

    @running.setter
    def running(self, value: bool) -> None:
        self._running = value

    def get_grid_state(self) -> List[List[int]]:
        """Return grid as 0/1/2 for JSON (list of lists)."""
        with self._lock:
            return self._grid.tolist()

    def get_step(self) -> int:
        with self._lock:
            return self._step

    def get_populations(self) -> Tuple[int, int]:
        with self._lock:
            prey, pred = grid_counts_np(self._grid)
            return int(prey), int(pred)

    def get_history(self) -> List[Tuple[int, int]]:
        with self._lock:
            return copy.deepcopy(self._history)

    def get_metrics(self) -> dict:
        with self._lock:
            prey, pred = grid_counts_np(self._grid)
            entropy = spatial_entropy_np(self._grid)
            period, has_osc = oscillation_period(self._history)
            stability = stability_indicator(self._history)
            return {
                "step": self._step,
                "prey": int(prey),
                "predator": int(pred),
                "spatial_entropy": round(entropy, 4),
                "oscillation_period": round(period, 2),
                "oscillation_detected": has_osc,
                "stability": round(stability, 4),
            }

