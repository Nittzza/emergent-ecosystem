/**
 * Graphs page: two population-over-time charts.
 * 1. Original model (from /api/history).
 * 2. Collapsing simulation (from /api/history/collapse).
 */
(function () {
  const CHART_OPTIONS = {
    responsive: true,
    maintainAspectRatio: false,
    animation: { duration: 0 },
    plugins: {
      legend: { labels: { color: '#e6edf3' } },
    },
    scales: {
      x: { ticks: { color: '#8b949e', maxTicksLimit: 14 }, grid: { color: '#30363d' } },
      y: { ticks: { color: '#8b949e' }, grid: { color: '#30363d' } },
    },
  };

  const colorA = '#00d4ff';
  const colorB = '#ff00aa';

  let chartPopulation = null;
  let chartCollapse = null;
  let pollInterval = null;

  function ensureCharts() {
    if (chartPopulation) return;

    chartPopulation = new Chart(document.getElementById('chart-population'), {
      type: 'line',
      data: {
        labels: [],
        datasets: [
          { label: 'Population A', data: [], borderColor: colorA, backgroundColor: 'rgba(0,212,255,0.12)', fill: true, tension: 0.2, pointRadius: 0 },
          { label: 'Population B', data: [], borderColor: colorB, backgroundColor: 'rgba(255,0,170,0.12)', fill: true, tension: 0.2, pointRadius: 0 },
        ],
      },
      options: {
        ...CHART_OPTIONS,
        scales: {
          ...CHART_OPTIONS.scales,
          x: { ...CHART_OPTIONS.scales.x, title: { display: true, text: 'Time (step)', color: '#8b949e' } },
          y: { ...CHART_OPTIONS.scales.y, title: { display: true, text: 'Population', color: '#8b949e' } },
        },
      },
    });

    const collapseEl = document.getElementById('chart-collapse');
    if (collapseEl) {
      chartCollapse = new Chart(collapseEl, {
        type: 'line',
        data: {
          labels: [],
          datasets: [
            { label: 'Population A', data: [], borderColor: colorA, backgroundColor: 'rgba(0,212,255,0.12)', fill: true, tension: 0.2, pointRadius: 0 },
            { label: 'Population B', data: [], borderColor: colorB, backgroundColor: 'rgba(255,0,170,0.12)', fill: true, tension: 0.2, pointRadius: 0 },
          ],
        },
        options: {
          ...CHART_OPTIONS,
          scales: {
            ...CHART_OPTIONS.scales,
            x: { ...CHART_OPTIONS.scales.x, title: { display: true, text: 'Time (step)', color: '#8b949e' } },
            y: { ...CHART_OPTIONS.scales.y, title: { display: true, text: 'Population', color: '#8b949e' } },
          },
        },
      });
    }
  }

  function updatePopulationChart(history) {
    ensureCharts();
    if (!chartPopulation || !history || !history.length) return;
    const steps = history.map((_, i) => i);
    chartPopulation.data.labels = steps;
    chartPopulation.data.datasets[0].data = history.map(([a]) => a);
    chartPopulation.data.datasets[1].data = history.map(([, b]) => b);
    chartPopulation.update('none');
  }

  function updateCollapseChart(history) {
    if (!chartCollapse || !history || !history.length) return;
    const steps = history.map((_, i) => i);
    chartCollapse.data.labels = steps;
    chartCollapse.data.datasets[0].data = history.map(([a]) => a);
    chartCollapse.data.datasets[1].data = history.map(([, b]) => b);
    chartCollapse.update('none');
  }

  function poll() {
    apiGet('/api/history')
      .then((data) => { if (data.history && data.history.length) updatePopulationChart(data.history); })
      .catch(() => {});
    apiGet('/api/history/collapse')
      .then((data) => { if (data.history && data.history.length) updateCollapseChart(data.history); })
      .catch(() => {});
  }

  function startPolling() {
    if (pollInterval != null) return;
    ensureCharts();
    poll();
    pollInterval = setInterval(poll, 200);
  }

  if (typeof Chart !== 'undefined') {
    startPolling();
  }
})();
