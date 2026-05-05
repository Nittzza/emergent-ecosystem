"""
FastAPI backend for the Ecosystem CA Simulator.
Serves static files and exposes API for simulation state and control.
"""
import asyncio
import threading
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from simulation_engine import SimulationEngine

# Paths: run from project root (ecosystem-ca-simulator)
BASE = Path(__file__).resolve().parent.parent
FRONTEND = BASE / "frontend"
STATIC = BASE / "static"

# Two engines: original (with APRA) and collapsing (no APRA)
engine: SimulationEngine = SimulationEngine(rows=60, cols=80)
engine_collapse: SimulationEngine = SimulationEngine(rows=60, cols=80, collapse=True)
_loop: asyncio.AbstractEventLoop | None = None
_tick_interval = 0.2
_tick_interval_collapse = 0.2


def _run_loop():
    global _loop
    _loop = asyncio.new_event_loop()
    asyncio.set_event_loop(_loop)
    _loop.run_forever()


async def _simulation_loop():
    while True:
        await asyncio.sleep(_tick_interval)
        if engine.running:
            engine.step()


async def _simulation_loop_collapse():
    while True:
        await asyncio.sleep(_tick_interval_collapse)
        if engine_collapse.running:
            engine_collapse.step()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start background thread for simulation loop
    thread = threading.Thread(target=_run_loop, daemon=True)
    thread.start()
    # Wait for loop to be set
    while _loop is None:
        await asyncio.sleep(0.01)
    _loop.call_soon_threadsafe(lambda: asyncio.ensure_future(_simulation_loop()))
    _loop.call_soon_threadsafe(lambda: asyncio.ensure_future(_simulation_loop_collapse()))
    yield
    engine.running = False
    engine_collapse.running = False


app = FastAPI(title="Ecosystem CA Simulator", lifespan=lifespan)

# Mount static assets
app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


@app.get("/")
async def index():
    return FileResponse(FRONTEND / "index.html")


@app.get("/simulation")
async def simulation_page():
    return FileResponse(FRONTEND / "simulation.html")


@app.get("/graphs")
async def graphs_page():
    return FileResponse(FRONTEND / "graphs.html")


@app.get("/metrics")
async def metrics_page():
    return FileResponse(FRONTEND / "metrics.html")


# ---------- API ----------

@app.get("/api/state")
def get_state():
    """Original model: grid, step, prey, predator."""
    grid = engine.get_grid_state()
    step = engine.get_step()
    prey, predator = engine.get_populations()
    return {
        "grid": grid,
        "step": step,
        "prey": prey,
        "predator": predator,
        "rows": engine.rows,
        "cols": engine.cols,
    }


@app.get("/api/state/collapse")
def get_state_collapse():
    """Collapsing simulation: grid, step, prey, predator (no APRA, prey → 0)."""
    grid = engine_collapse.get_grid_state()
    step = engine_collapse.get_step()
    prey, predator = engine_collapse.get_populations()
    return {
        "grid": grid,
        "step": step,
        "prey": prey,
        "predator": predator,
        "rows": engine_collapse.rows,
        "cols": engine_collapse.cols,
    }


@app.get("/api/history")
def get_history():
    """Time series of (prey, predator) for original model."""
    return {"history": engine.get_history()}


@app.get("/api/history/collapse")
def get_history_collapse():
    """Time series of (prey, predator) for collapsing simulation."""
    return {"history": engine_collapse.get_history()}


@app.get("/api/metrics")
def get_metrics():
    """Cluster counts, spatial entropy, oscillation period, stability."""
    return engine.get_metrics()


@app.post("/api/start")
def start_simulation():
    engine.running = True
    return {"status": "running"}


@app.post("/api/pause")
def pause_simulation():
    engine.running = False
    return {"status": "paused"}


@app.post("/api/reset")
def reset_simulation():
    engine.running = False
    engine.reset()
    return {"status": "reset"}


@app.post("/api/step")
def step_once():
    """Advance one timestep (original model, e.g. when paused)."""
    engine.step()
    return get_state()


@app.put("/api/speed")
def set_speed(speed: float = 0.2):
    """Set tick interval for original model (lower = faster). Clamp to 0.05--2.0."""
    global _tick_interval
    _tick_interval = max(0.05, min(2.0, speed))
    return {"speed": _tick_interval}


@app.post("/api/start/collapse")
def start_simulation_collapse():
    engine_collapse.running = True
    return {"status": "running"}


@app.post("/api/pause/collapse")
def pause_simulation_collapse():
    engine_collapse.running = False
    return {"status": "paused"}


@app.post("/api/reset/collapse")
def reset_simulation_collapse():
    engine_collapse.running = False
    engine_collapse.reset()
    return {"status": "reset"}


@app.post("/api/step/collapse")
def step_once_collapse():
    """Advance one timestep for collapsing simulation."""
    engine_collapse.step()
    return get_state_collapse()


@app.put("/api/speed/collapse")
def set_speed_collapse(speed: float = 0.2):
    """Set tick interval for collapsing simulation (lower = faster)."""
    global _tick_interval_collapse
    _tick_interval_collapse = max(0.05, min(2.0, speed))
    return {"speed": _tick_interval_collapse}
