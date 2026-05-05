# Ecosystem CA Simulator

A full-stack web application that visualizes an emergent ecosystem simulation using Cellular Automata. Two agent types (prey A and predator B) interact on a 2D grid with local rules, producing population dynamics and spatial patterns.

## Project structure

```
ecosystem-ca-simulator/
├── backend/
│   ├── main.py           # FastAPI app, routes, API
│   ├── simulation_engine.py
│   ├── agents.py
│   ├── rules.py
│   └── metrics.py
├── frontend/
│   ├── index.html
│   ├── simulation.html
│   ├── graphs.html
│   └── metrics.html
├── static/
│   ├── js/
│   │   ├── simulation.js
│   │   ├── graphs.js
│   │   └── ui.js
│   └── css/
│       └── style.css
├── requirements.txt
└── README.md
```

## Run the application

From the project root (`ecosystem-ca-simulator/`):

```bash
pip install -r requirements.txt
cd backend && uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Then open **http://localhost:8000** in your browser.

## Features

- **Simulation**: Animated 2D grid (HTML Canvas), Start/Pause/Reset, speed slider, real-time prey and predator counts.
- **Graphs**: Population vs time, predator–prey phase diagram, oscillation view (Chart.js).
- **Metrics**: Cluster counts (prey/predator), spatial entropy, oscillation period, stability indicator.

Design: dark theme, neon cyan (prey) and magenta (predator), research-dashboard style.
