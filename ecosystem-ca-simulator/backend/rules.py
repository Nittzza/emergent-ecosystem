"""
Cellular Automata rules for the ecosystem simulation.
Uses numpy arrays: grid values 0=empty, 1=Species A, 2=Species B.

Species A: replicates if 2–3 neighbors are A; random decay; random movement to empty.
Species B: survives only if ≥1 neighbor is A; dies after N steps without A;
          moves toward higher A density; reproduces if energy threshold reached.
"""
import numpy as np
from numpy.typing import NDArray
from typing import Optional, Tuple

# Cell types
EMPTY = 0
A = 1
B = 2

# Species A (prey) – tuned to stay reasonably abundant
A_REPLICATE_MIN = 2
A_REPLICATE_MAX = 3
A_REPLICATE_PROB = 0.8   # slightly higher replication
A_DECAY_PROB = 0.02      # slightly lower natural death
A_MOVE_PROB = 0.35

# Species B (predator) – tuned to be rarer and more fragile
B_STARVE_AFTER_STEPS = 3
B_ENERGY_GAIN_PER_A_NEIGHBOR = 0.18
B_ENERGY_COST_PER_STEP = 0.10
B_REPRODUCTION_ENERGY = 0.9
B_REPRODUCTION_PROB = 0.16

# Collapse mode (no APRA): prey fragile, predators strong → prey count goes to 0
A_COLLAPSE_REPLICATE_PROB = 0.35
A_COLLAPSE_DECAY_PROB = 0.12
A_COLLAPSE_MOVE_PROB = 0.25
B_COLLAPSE_STARVE_AFTER_STEPS = 5
B_COLLAPSE_ENERGY_GAIN_PER_A_NEIGHBOR = 0.35
B_COLLAPSE_ENERGY_COST_PER_STEP = 0.05
B_COLLAPSE_REPRODUCTION_ENERGY = 0.6
B_COLLAPSE_REPRODUCTION_PROB = 0.4


def compute_neighbor_counts(grid: NDArray[np.uint8]) -> Tuple[NDArray, NDArray, NDArray]:
    """
    Compute 8-neighbor counts (with periodic boundaries) for A, B, and empty.
    Returns (count_A, count_B, count_empty), each shape = grid.shape.
    """
    R, C = grid.shape
    count_A = np.zeros((R, C), dtype=np.int32)
    count_B = np.zeros((R, C), dtype=np.int32)
    count_empty = np.zeros((R, C), dtype=np.int32)
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            if di == 0 and dj == 0:
                continue
            shifted = np.roll(np.roll(grid, -di, axis=0), -dj, axis=1)
            count_A += (shifted == A)
            count_B += (shifted == B)
            count_empty += (shifted == EMPTY)
    return count_A, count_B, count_empty


def apply_species_a(
    grid: NDArray[np.uint8],
    count_A: NDArray,
    count_empty: NDArray,
    rng: np.random.Generator,
    collapse: bool = False,
) -> NDArray[np.uint8]:
    """
    1. Replication: empty cells with 2–3 A neighbors get A with probability.
    2. Decay: A cells turn empty with random decay probability.
    3. Movement: A cells move to random nearby empty cell with probability.
    When collapse=True, prey are fragile (low replicate, high decay) so prey → 0.
    """
    rep_prob = A_COLLAPSE_REPLICATE_PROB if collapse else A_REPLICATE_PROB
    decay_prob = A_COLLAPSE_DECAY_PROB if collapse else A_DECAY_PROB
    move_prob = A_COLLAPSE_MOVE_PROB if collapse else A_MOVE_PROB

    R, C = grid.shape
    next_grid = grid.copy()

    # 1. Replication on empty cells
    empty_mask = (grid == EMPTY)
    rep_cond = (count_A >= A_REPLICATE_MIN) & (count_A <= A_REPLICATE_MAX) & empty_mask
    rep_roll = rng.random((R, C))
    next_grid[(rep_cond & (rep_roll < rep_prob))] = A

    # 2. Decay: A -> empty
    a_mask = (next_grid == A)
    decay_roll = rng.random((R, C))
    next_grid[(a_mask & (decay_roll < decay_prob))] = EMPTY

    # 3. Movement: A cells randomly move to an empty neighbor
    # Recompute empty after replication and decay
    still_A = (next_grid == A)
    count_A_after, _, count_empty_after = compute_neighbor_counts(next_grid)
    # Only consider A cells that have at least one empty neighbor
    can_move = still_A & (count_empty_after >= 1) & (rng.random((R, C)) < move_prob)
    ai, aj = np.where(can_move)
    for idx in rng.permutation(len(ai)):
        i, j = ai[idx], aj[idx]
        if next_grid[i, j] != A:
            continue
        # Collect empty 8-neighbors
        neighbors = []
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if di == 0 and dj == 0:
                    continue
                ni, nj = (i + di) % R, (j + dj) % C
                if next_grid[ni, nj] == EMPTY:
                    neighbors.append((ni, nj))
        if not neighbors:
            continue
        ni, nj = neighbors[rng.integers(0, len(neighbors))]
        next_grid[ni, nj] = A
        next_grid[i, j] = EMPTY
    return next_grid


def apply_species_b(
    grid: NDArray[np.uint8],
    count_A: NDArray,
    count_empty: NDArray,
    b_starvation: NDArray[np.int32],
    b_energy: NDArray[np.float64],
    rng: np.random.Generator,
    collapse: bool = False,
) -> Tuple[NDArray[np.uint8], NDArray[np.int32], NDArray[np.float64]]:
    """
    1. Death: B with no A neighbor increments starvation; dies if starvation > threshold.
    2. Energy: B with ≥1 A neighbor gains energy and resets starvation; else pays cost.
    3. Reproduction: B with energy >= threshold may place offspring in empty neighbor (toward A).
    4. Movement: B moves toward empty neighbor with highest A density (count_A).
    When collapse=True, predators are strong (high gain, low cost) so prey → 0.
    """
    starve_after = B_COLLAPSE_STARVE_AFTER_STEPS if collapse else B_STARVE_AFTER_STEPS
    energy_gain = B_COLLAPSE_ENERGY_GAIN_PER_A_NEIGHBOR if collapse else B_ENERGY_GAIN_PER_A_NEIGHBOR
    energy_cost = B_COLLAPSE_ENERGY_COST_PER_STEP if collapse else B_ENERGY_COST_PER_STEP
    rep_energy = B_COLLAPSE_REPRODUCTION_ENERGY if collapse else B_REPRODUCTION_ENERGY
    rep_prob = B_COLLAPSE_REPRODUCTION_PROB if collapse else B_REPRODUCTION_PROB

    R, C = grid.shape
    next_grid = grid.copy()
    next_starvation = b_starvation.copy()
    next_energy = b_energy.copy()

    is_B = (grid == B)
    has_A_neighbor = (count_A >= 1)

    # 1. Starvation: no A neighbor -> increment; has A -> reset to 0
    next_starvation[is_B & ~has_A_neighbor] = b_starvation[is_B & ~has_A_neighbor] + 1
    next_starvation[is_B & has_A_neighbor] = 0
    # Death
    next_grid[(next_grid == B) & (next_starvation > starve_after)] = EMPTY
    next_starvation[next_grid != B] = 0
    next_energy[next_grid != B] = 0.0

    # 2. Energy update for surviving B
    still_B = (next_grid == B)
    next_energy[still_B & has_A_neighbor] = np.minimum(
        1.0,
        next_energy[still_B & has_A_neighbor] + energy_gain * count_A[still_B & has_A_neighbor]
    )
    next_energy[still_B] -= energy_cost
    next_energy[next_energy < 0] = 0

    # 3. Reproduction: B with energy >= threshold -> place B in empty neighbor (prefer higher A density)
    # Recompute counts after deaths
    count_A2, _, count_empty2 = compute_neighbor_counts(next_grid)
    bi, bj = np.where((next_grid == B) & (next_energy >= rep_energy) & (count_empty2 >= 1))
    for i, j in zip(bi, bj):
        if next_grid[i, j] != B or next_energy[i, j] < rep_energy:
            continue
        if rng.random() >= rep_prob:
            continue
        best_empty = None
        best_count = -1
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if di == 0 and dj == 0:
                    continue
                ni, nj = (i + di) % R, (j + dj) % C
                if next_grid[ni, nj] != EMPTY:
                    continue
                # Prefer neighbor with higher A density (count_A at that cell)
                if count_A2[ni, nj] >= best_count:
                    best_count = count_A2[ni, nj]
                    best_empty = (ni, nj)
        if best_empty is not None:
            ni, nj = best_empty
            next_grid[ni, nj] = B
            next_starvation[ni, nj] = 0
            next_energy[ni, nj] = next_energy[i, j] / 2
            next_energy[i, j] /= 2

    # 4. Movement: B moves toward empty neighbor with highest count_A
    still_B = (next_grid == B)
    count_A3, _, count_empty3 = compute_neighbor_counts(next_grid)
    bi, bj = np.where(still_B & (count_empty3 >= 1))
    for idx in rng.permutation(len(bi)):
        i, j = bi[idx], bj[idx]
        if next_grid[i, j] != B:
            continue
        best_empty = None
        best_count = -1
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if di == 0 and dj == 0:
                    continue
                ni, nj = (i + di) % R, (j + dj) % C
                if next_grid[ni, nj] != EMPTY:
                    continue
                if count_A3[ni, nj] > best_count:
                    best_count = count_A3[ni, nj]
                    best_empty = (ni, nj)
        if best_empty is not None and rng.random() < 0.5:
            ni, nj = best_empty
            next_grid[ni, nj] = B
            next_starvation[ni, nj] = next_starvation[i, j]
            next_energy[ni, nj] = next_energy[i, j]
            next_grid[i, j] = EMPTY
            next_starvation[i, j] = 0
            next_energy[i, j] = 0
    return next_grid, next_starvation, next_energy


def apply_timestep(
    grid: NDArray[np.uint8],
    b_starvation: NDArray[np.int32],
    b_energy: NDArray[np.float64],
    seed: Optional[int] = None,
    collapse: bool = False,
) -> Tuple[NDArray[np.uint8], NDArray[np.int32], NDArray[np.float64]]:
    """
    One timestep:
    1. Compute neighbor counts
    2. Update A (replicate, decay, move)
    3. Update B (death, energy, reproduce, move)
    When collapse=True, prey are fragile and predators strong → prey count goes to 0.
    Returns (updated_grid, updated_b_starvation, updated_b_energy).
    """
    rng = np.random.default_rng(seed)
    count_A, count_B, count_empty = compute_neighbor_counts(grid)

    # Phase 1: Species A
    grid = apply_species_a(grid, count_A, count_empty, rng, collapse=collapse)
    count_A, _, count_empty = compute_neighbor_counts(grid)

    # Phase 2: Species B
    grid, b_starvation, b_energy = apply_species_b(
        grid, count_A, count_empty, b_starvation, b_energy, rng, collapse=collapse
    )
    return grid, b_starvation, b_energy

