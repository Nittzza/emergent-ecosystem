/**
 * Two independent simulations: original model + collapsing model.
 * Each has its own Controls (Start, Pause, Reset, Speed, Step). Two canvases.
 */
(function () {
  const canvas = document.getElementById('grid-canvas');
  const canvasCollapse = document.getElementById('grid-canvas-collapse');
  const ctx = canvas ? canvas.getContext('2d') : null;
  const ctxCollapse = canvasCollapse ? canvasCollapse.getContext('2d') : null;
  const statStep = document.getElementById('stat-step');
  const statStepCollapse = document.getElementById('stat-step-collapse');
  const statPrey = document.getElementById('stat-prey');
  const statPredator = document.getElementById('stat-predator');
  const statPreyCollapse = document.getElementById('stat-prey-collapse');
  const statPredatorCollapse = document.getElementById('stat-predator-collapse');

  const COLOR_PREY = '#00d4ff';
  const COLOR_PREDATOR = '#ff00aa';
  const GLOW_PREY = 'rgba(0, 212, 255, 0.85)';
  const GLOW_PREDATOR = 'rgba(255, 0, 170, 0.85)';
  const OUTER_GLOW_PREY = 'rgba(0, 212, 255, 0.35)';
  const OUTER_GLOW_PREDATOR = 'rgba(255, 0, 170, 0.35)';
  const CANVAS_BG = '#080c10';
  const TRANSITION_SPEED = 0.22;

  let state = { grid: [], rows: 0, cols: 0, step: 0, prey: 0, predator: 0 };
  let stateCollapse = { grid: [], rows: 0, cols: 0, step: 0, prey: 0, predator: 0 };
  let displayGrid = [];
  let displayGridCollapse = [];
  let gridRows = 0, gridCols = 0, gridRowsCollapse = 0, gridColsCollapse = 0;
  let animationId = null;
  let fetchInFlight = false;

  function mapSpeedSliderToInterval(sliderVal) {
    const t = (parseInt(sliderVal, 10) - 1) / 9;
    return 2.0 - t * (2.0 - 0.05);
  }

  function ensureDisplayGrid(dispGrid, rows, cols) {
    if (dispGrid.length === rows && dispGrid[0] && dispGrid[0].length === cols) return;
    dispGrid.length = 0;
    for (let i = 0; i < rows; i++) {
      dispGrid[i] = [];
      for (let j = 0; j < cols; j++) dispGrid[i][j] = 0;
    }
  }

  function applyStateToDisplay(srcState, dispGrid, rows, cols) {
    const grid = srcState.grid;
    if (!grid.length || !rows || !cols) return;
    ensureDisplayGrid(dispGrid, rows, cols);
    for (let i = 0; i < rows; i++) {
      for (let j = 0; j < cols; j++) {
        const target = grid[i][j];
        let d = dispGrid[i][j];
        dispGrid[i][j] = d + (target - d) * TRANSITION_SPEED;
      }
    }
  }

  function drawGlowingCircle(c, cx, cy, radius, color, glowColor, outerGlowColor, opacity) {
    if (opacity <= 0.001) return;
    const alpha = Math.min(1, opacity);
    c.save();
    c.globalAlpha = alpha * 0.5;
    c.shadowBlur = radius * 5;
    c.shadowColor = outerGlowColor;
    c.fillStyle = color;
    c.beginPath();
    c.arc(cx, cy, radius * 1.2, 0, Math.PI * 2);
    c.fill();
    c.shadowBlur = radius * 3;
    c.shadowColor = glowColor;
    c.globalAlpha = alpha;
    const g = c.createRadialGradient(cx, cy, 0, cx, cy, radius);
    g.addColorStop(0, color);
    g.addColorStop(0.5, color);
    g.addColorStop(1, 'transparent');
    c.fillStyle = g;
    c.beginPath();
    c.arc(cx, cy, radius, 0, Math.PI * 2);
    c.fill();
    c.restore();
  }

  function drawGridOnCanvas(c, dispGrid, rows, cols, w, h, statPreyEl, statPredatorEl, srcState) {
    if (!c || !rows || !cols) return;
    const cellW = w / cols;
    const cellH = h / rows;
    const radius = Math.min(cellW, cellH) * 0.38;
    const cxOffset = cellW * 0.5;
    const cyOffset = cellH * 0.5;

    c.fillStyle = CANVAS_BG;
    c.fillRect(0, 0, w, h);

    for (let i = 0; i < rows; i++) {
      for (let j = 0; j < cols; j++) {
        const d = dispGrid[i] && dispGrid[i][j] !== undefined ? dispGrid[i][j] : 0;
        const cx = j * cellW + cxOffset;
        const cy = i * cellH + cyOffset;
        if (d > 0.5 && d < 1.5) {
          drawGlowingCircle(c, cx, cy, radius, COLOR_PREY, GLOW_PREY, OUTER_GLOW_PREY, Math.min(1, d - 0.5));
        } else if (d >= 1.5) {
          drawGlowingCircle(c, cx, cy, radius, COLOR_PREDATOR, GLOW_PREDATOR, OUTER_GLOW_PREDATOR, Math.min(1, d - 1.5));
        }
      }
    }

    if (statPreyEl) statPreyEl.textContent = srcState.prey;
    if (statPredatorEl) statPredatorEl.textContent = srcState.predator;
  }

  function tick() {
    if (!fetchInFlight) {
      fetchInFlight = true;
      Promise.all([apiGet('/api/state'), apiGet('/api/state/collapse')])
        .then(([data, dataCollapse]) => {
          state = { grid: data.grid, rows: data.rows, cols: data.cols, step: data.step, prey: data.prey, predator: data.predator };
          stateCollapse = { grid: dataCollapse.grid, rows: dataCollapse.rows, cols: dataCollapse.cols, step: dataCollapse.step, prey: dataCollapse.prey, predator: dataCollapse.predator };
          gridRows = data.rows;
          gridCols = data.cols;
          gridRowsCollapse = dataCollapse.rows;
          gridColsCollapse = dataCollapse.cols;
        })
        .catch(() => {})
        .finally(() => { fetchInFlight = false; });
    }

    applyStateToDisplay(state, displayGrid, gridRows || state.rows, gridCols || state.cols);
    applyStateToDisplay(stateCollapse, displayGridCollapse, gridRowsCollapse || stateCollapse.rows, gridColsCollapse || stateCollapse.cols);

    if (statStep) statStep.textContent = state.step;
    if (statStepCollapse) statStepCollapse.textContent = stateCollapse.step;
    if (ctx) drawGridOnCanvas(ctx, displayGrid, gridRows || state.rows, gridCols || state.cols, canvas.width, canvas.height, statPrey, statPredator, state);
    if (ctxCollapse) drawGridOnCanvas(ctxCollapse, displayGridCollapse, gridRowsCollapse || stateCollapse.rows, gridColsCollapse || stateCollapse.cols, canvasCollapse.width, canvasCollapse.height, statPreyCollapse, statPredatorCollapse, stateCollapse);

    animationId = requestAnimationFrame(tick);
  }

  function startLoop() {
    if (animationId != null) return;
    animationId = requestAnimationFrame(tick);
  }

  function stopLoop() {
    if (animationId != null) {
      cancelAnimationFrame(animationId);
      animationId = null;
    }
  }

  // ----- Original model controls -----
  const btnStart = document.getElementById('btn-start');
  const btnPause = document.getElementById('btn-pause');
  const btnReset = document.getElementById('btn-reset');
  const speedSlider = document.getElementById('speed-slider');
  const speedValue = document.getElementById('speed-value');

  if (btnStart) btnStart.addEventListener('click', () => apiPost('/api/start').then(() => startLoop()).catch(() => {}));
  if (btnPause) btnPause.addEventListener('click', () => apiPost('/api/pause').then(() => startLoop()).catch(() => {}));
  if (btnReset) {
    btnReset.addEventListener('click', () => {
      apiPost('/api/reset')
        .then(() => apiGet('/api/state'))
        .then((data) => {
          state = { grid: data.grid, rows: data.rows, cols: data.cols, step: data.step, prey: data.prey, predator: data.predator };
          gridRows = data.rows;
          gridCols = data.cols;
          ensureDisplayGrid(displayGrid, data.rows, data.cols);
          for (let i = 0; i < data.rows; i++)
            for (let j = 0; j < data.cols; j++) displayGrid[i][j] = data.grid[i][j];
        })
        .catch(() => {});
    });
  }
  if (speedSlider) {
    speedSlider.addEventListener('input', () => {
      const val = speedSlider.value;
      speedValue.textContent = val;
      apiPut('/api/speed', { speed: mapSpeedSliderToInterval(val).toString() }).catch(() => {});
    });
  }

  // ----- Collapsing model controls -----
  const btnStartCollapse = document.getElementById('btn-start-collapse');
  const btnPauseCollapse = document.getElementById('btn-pause-collapse');
  const btnResetCollapse = document.getElementById('btn-reset-collapse');
  const speedSliderCollapse = document.getElementById('speed-slider-collapse');
  const speedValueCollapse = document.getElementById('speed-value-collapse');

  if (btnStartCollapse) btnStartCollapse.addEventListener('click', () => apiPost('/api/start/collapse').then(() => startLoop()).catch(() => {}));
  if (btnPauseCollapse) btnPauseCollapse.addEventListener('click', () => apiPost('/api/pause/collapse').then(() => startLoop()).catch(() => {}));
  if (btnResetCollapse) {
    btnResetCollapse.addEventListener('click', () => {
      apiPost('/api/reset/collapse')
        .then(() => apiGet('/api/state/collapse'))
        .then((data) => {
          stateCollapse = { grid: data.grid, rows: data.rows, cols: data.cols, step: data.step, prey: data.prey, predator: data.predator };
          gridRowsCollapse = data.rows;
          gridColsCollapse = data.cols;
          ensureDisplayGrid(displayGridCollapse, data.rows, data.cols);
          for (let i = 0; i < data.rows; i++)
            for (let j = 0; j < data.cols; j++) displayGridCollapse[i][j] = data.grid[i][j];
        })
        .catch(() => {});
    });
  }
  if (speedSliderCollapse) {
    speedSliderCollapse.addEventListener('input', () => {
      const val = speedSliderCollapse.value;
      speedValueCollapse.textContent = val;
      apiPut('/api/speed/collapse', { speed: mapSpeedSliderToInterval(val).toString() }).catch(() => {});
    });
  }

  // Initial load and start render loop
  Promise.all([
    apiGet('/api/state').catch(() => ({ grid: [], rows: 60, cols: 80, step: 0, prey: 0, predator: 0 })),
    apiGet('/api/state/collapse').catch(() => ({ grid: [], rows: 60, cols: 80, step: 0, prey: 0, predator: 0 }))
  ]).then(([data, dataCollapse]) => {
    state = { grid: data.grid || [], rows: data.rows || 60, cols: data.cols || 80, step: data.step || 0, prey: data.prey || 0, predator: data.predator || 0 };
    stateCollapse = { grid: dataCollapse.grid || [], rows: dataCollapse.rows || 60, cols: dataCollapse.cols || 80, step: dataCollapse.step || 0, prey: dataCollapse.prey || 0, predator: dataCollapse.predator || 0 };
    gridRows = state.rows;
    gridCols = state.cols;
    gridRowsCollapse = stateCollapse.rows;
    gridColsCollapse = stateCollapse.cols;
    ensureDisplayGrid(displayGrid, state.rows, state.cols);
    ensureDisplayGrid(displayGridCollapse, stateCollapse.rows, stateCollapse.cols);
    for (let i = 0; i < state.rows; i++)
      for (let j = 0; j < state.cols; j++) {
        displayGrid[i][j] = state.grid[i] ? state.grid[i][j] : 0;
        if (i < stateCollapse.rows && j < stateCollapse.cols) displayGridCollapse[i][j] = stateCollapse.grid[i] ? stateCollapse.grid[i][j] : 0;
      }
    startLoop();
  });
})();
