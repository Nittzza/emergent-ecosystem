# Ecosystem CA Simulator — Project Presentation

A beginner-friendly, head-to-toe overview of the project: what it does, how it works, and where the code lives.

---

## 1. What Is This Project?

**Ecosystem CA Simulator** is a web app that simulates a predator–prey ecosystem on a 2D grid. Each cell can be:

- **Empty** (0)
- **Prey** (Species A, 1)
- **Predator** (Species B, 2)

Agents follow simple local rules (reproduce, move, eat, starve). From these rules, population dynamics emerge: sometimes the system stays balanced, sometimes it collapses. The project shows both outcomes side by side.

---

## 2. The Big Picture: Two Simulations

| Simulation | What it does | Outcome |
|------------|--------------|---------|
| **Original model** | Local rules + APRA (global controller) | Stays balanced; prey outnumber predators |
| **Collapsing model** | Local rules only, no APRA; different parameters | Prey go to zero; system collapses |

Both use the same grid size and step count, but different rules and parameters.

---

## 3. The Three Metrics (What They Mean & How They’re Calculated)

### 3.1 Spatial Entropy

**What it means (simple):**  
“How mixed are prey and predators on the grid?”

- **Higher** (e.g. ~1.0): Species are well mixed; no big blobs of only prey or only predators.
- **Lower**: More clumping; separate patches of prey and predators.

**How it’s calculated:**

1. Slide a 3×3 window over the grid.
2. For each window, count how many cells are empty, prey, and predator.
3. Compute Shannon entropy for that distribution:  
   \( H = -\sum p \log_2(p) \) for each type.
4. Average over all windows.

**Code location:** `backend/metrics.py` — function `spatial_entropy_np` (lines 19–43)

---

### 3.2 Population Oscillation Period

**What it means (simple):**  
“Are prey and predator numbers going up and down in a regular cycle?”

- **Detected** (e.g. “42 steps”): There is a repeating cycle; the period is the number of steps for one full cycle.
- **Not detected**: No clear regular cycle.

**How it’s calculated:**

1. Use the prey time series (prey count at each step).
2. Compute autocorrelation: how similar is the series to itself when shifted by \(k\) steps?
3. Search for the shift \(k\) (between 2 and 200) with the highest correlation.
4. If that correlation is above 0.3, oscillation is “detected” and the period is \(k\).

**Code location:** `backend/metrics.py` — function `oscillation_period` (lines 46–68)

---

### 3.3 System Stability Indicator

**What it means (simple):**  
“How steady is the total population (prey + predators) over recent steps?”

- **Close to 1** (e.g. 0.99): Very stable; total population barely changes.
- **Close to 0**: Unstable; total population swings a lot.

**How it’s calculated:**

1. Take the last 50 steps.
2. For each step, compute total population = prey + predator.
3. Compute mean and variance of that total.
4. Coefficient of variation: \( CV = \sqrt{\text{variance}} / \text{mean} \)
5. Stability = \( 1 / (1 + CV) \)

So: low variance → low CV → stability near 1; high variance → high CV → stability near 0.

**Code location:** `backend/metrics.py` — function `stability_indicator` (lines 71–85)

---

## 4. APRA: Adaptive Predator Regulation Algorithm

### 4.1 What Problem It Solves

With only local rules (reproduction, movement, predation, starvation), predators often overgrow and prey collapse. APRA adds a **global controller** that nudges the system toward a target ratio: prey ≈ 10× predators.

### 4.2 What APRA Does (Simple)

- **If predators are too many** relative to prey (more than 1 predator per 10 prey):  
  Add extra mortality to predators so their numbers drop.
- **If the ratio is OK**: Do nothing extra; let local rules run.

So APRA acts like a “safety valve” when predators get too abundant.

### 4.3 The Math

- \(P\) = total prey  
- \(Q\) = total predators  
- Target: \(Q \leq P/10\)

**Base extra death probability (when \(Q > P/10\)):**

\[
p_{\text{extra}} = \frac{Q - P/10}{Q}
\]

So the more predators exceed the target, the higher the extra death probability.

**Adaptive gain:**  
The strength of this effect is scaled by how much the prey:predator ratio has been varying recently (coefficient of variation). More variation → stronger regulation; less variation → weaker regulation. This reduces overshoot and keeps the system from oscillating too wildly.

### 4.4 How It Brings the System to Equilibrium

1. Without APRA: predators boom → prey crash → predators starve → often collapse or wild swings.
2. With APRA: when predators get too many, extra mortality kicks in → predator numbers drop → prey recover → ratio moves toward 10:1.
3. The adaptive gain makes the controller stronger when the system is unstable and gentler when it’s already balanced.

**Code location:** `backend/simulation_engine.py` — function `_enforce_prey_dominance` (lines 28–90)

---

## 5. Why One Simulation Stays Balanced and the Other Collapses

### 5.1 Where the Logic Lives

| What | File | Relevant parts |
|------|------|----------------|
| Local rules (prey & predator behavior) | `backend/rules.py` | `apply_species_a`, `apply_species_b`, `apply_timestep` |
| APRA & engine logic | `backend/simulation_engine.py` | `_enforce_prey_dominance`, `step()` |
| Two engines | `backend/main.py` | `engine` (original), `engine_collapse` (collapsing) |

### 5.2 Original Model (Does Not Collapse)

**Flow:**

1. Each step: `apply_timestep(..., collapse=False)` runs local rules with **balanced** parameters.
2. Then `_enforce_prey_dominance()` runs APRA and removes excess predators if needed.
3. Result: prey stay abundant, predators stay limited, system stays near equilibrium.

**Code:**

- `simulation_engine.py` lines 162–177: in `step()`, when `collapse=False`, APRA is called after the local rules.
- `rules.py` lines 19–31: parameters like `A_REPLICATE_PROB`, `B_STARVE_AFTER_STEPS`, etc. favor a balanced system.

### 5.3 Collapsing Model (Prey Go to Zero)

**Flow:**

1. Each step: `apply_timestep(..., collapse=True)` runs local rules with **collapse** parameters.
2. APRA is **never** called.
3. Collapse parameters make prey weak and predators strong → prey are overconsumed and go to zero.

**Code:**

- `simulation_engine.py` lines 171–174: when `collapse=True`, only local rules run; no APRA.
- `rules.py` lines 33–41: collapse parameters:
  - Prey: lower replicate (0.35 vs 0.8), higher decay (0.12 vs 0.02).
  - Predators: longer starvation tolerance (5 vs 3), higher energy gain (0.35 vs 0.18), lower cost (0.05 vs 0.10), easier reproduction.

### 5.4 Side-by-Side Summary

| Aspect | Original | Collapsing |
|--------|----------|------------|
| APRA | Yes | No |
| Prey replicate prob | 0.8 | 0.35 |
| Prey decay prob | 0.02 | 0.12 |
| Predator starve after | 3 steps | 5 steps |
| Predator energy gain | 0.18 | 0.35 |
| Predator energy cost | 0.10 | 0.05 |
| Outcome | Balanced | Prey → 0 |

---

## 6. Project Structure (Quick Reference)

```
ecosystem-ca-simulator/
├── backend/
│   ├── main.py              # FastAPI app, routes, two engines
│   ├── simulation_engine.py  # Grid, step logic, APRA
│   ├── rules.py             # Prey/predator local rules, collapse params
│   └── metrics.py           # Spatial entropy, oscillation, stability
├── frontend/
│   ├── index.html
│   ├── simulation.html      # Two grids + two control panels
│   ├── graphs.html          # Two population-over-time charts
│   └── metrics.html         # Metrics dashboard
└── static/
    ├── css/style.css
    └── js/
        ├── simulation.js    # Renders both grids
        ├── graphs.js        # Two charts
        └── metrics.js       # Fetches and displays metrics
```

---

## 7. One-Sentence Summary

**Ecosystem CA Simulator** runs two predator–prey simulations in parallel: one with APRA (stays balanced) and one without (collapses), so you can compare how a global controller changes emergent behavior, and track that with spatial entropy, oscillation period, and stability.
