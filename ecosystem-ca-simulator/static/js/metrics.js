/**
 * Metrics page: fetch /api/metrics and display dashboard.
 * Spatial entropy, population oscillation period, system stability indicator.
 */
(function () {
  const POLL_INTERVAL_MS = 250;

  const elements = {
    spatialEntropy: document.getElementById('metric-spatial-entropy'),
    oscillationPeriod: document.getElementById('metric-oscillation-period'),
    oscillationDesc: document.getElementById('metric-oscillation-desc'),
    stability: document.getElementById('metric-stability'),
    stabilityFill: document.getElementById('stability-fill'),
    metaStep: document.getElementById('meta-step'),
    metaPrey: document.getElementById('meta-prey'),
    metaPredator: document.getElementById('meta-predator'),
  };

  function setText(el, value) {
    if (el) el.textContent = value;
  }

  function updateDashboard(data) {
    if (!data) return;

    setText(elements.spatialEntropy, typeof data.spatial_entropy === 'number' ? data.spatial_entropy.toFixed(4) : '—');

    if (data.oscillation_detected && typeof data.oscillation_period === 'number') {
      setText(elements.oscillationPeriod, data.oscillation_period.toFixed(1) + ' steps');
      if (elements.oscillationDesc) elements.oscillationDesc.textContent = 'Oscillation detected; dominant period in steps.';
    } else {
      setText(elements.oscillationPeriod, data.oscillation_detected === false ? 'Not detected' : '—');
      if (elements.oscillationDesc) elements.oscillationDesc.textContent = 'Estimated dominant period (steps). Requires sufficient history.';
    }

    const stabilityVal = typeof data.stability === 'number' ? data.stability : 0;
    setText(elements.stability, stabilityVal.toFixed(4));
    if (elements.stabilityFill) {
      elements.stabilityFill.style.width = Math.min(100, Math.max(0, stabilityVal * 100)) + '%';
    }

    setText(elements.metaStep, typeof data.step === 'number' ? String(data.step) : '0');
    setText(elements.metaPrey, typeof data.prey === 'number' ? String(data.prey) : '0');
    setText(elements.metaPredator, typeof data.predator === 'number' ? String(data.predator) : '0');
  }

  function poll() {
    apiGet('/api/metrics')
      .then(updateDashboard)
      .catch(      function () {
        setText(elements.spatialEntropy, '—');
        setText(elements.oscillationPeriod, '—');
        setText(elements.stability, '—');
      });
  }

  poll();
  setInterval(poll, POLL_INTERVAL_MS);
})();
