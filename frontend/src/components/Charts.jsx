import { useState } from 'react';

function buildPath(points) {
  if (!points.length) return '';
  return points.map((pt, idx) => `${idx === 0 ? 'M' : 'L'} ${pt[0].toFixed(1)} ${pt[1].toFixed(1)}`).join(' ');
}

export function UtilizationForecastChart({ history = [], forecast = [] }) {
  const [hoverIdx, setHoverIdx] = useState(null);

  const histSample = history.slice(-48);
  const combined = [
    ...histSample.map((d) => ({
      label: d.label,
      cpu: d.cpu_pct,
      ram: d.ram_pct,
      net: d.network_mbps,
      isForecast: false,
    })),
    ...forecast.map((d) => ({
      label: d.hour_label,
      cpu: d.predicted_cpu ?? d.predicted_fleet_cpu,
      ram: d.predicted_ram ?? d.predicted_fleet_ram,
      cpuLower: d.cpu_lower,
      cpuUpper: d.cpu_upper,
      demandTier: d.demand_tier,
      isForecast: true,
    })),
  ];

  if (combined.length === 0) {
    return <div className="empty-chart">No utilization telemetry available</div>;
  }

  const width = 760;
  const height = 260;
  const pad = { top: 20, right: 18, bottom: 34, left: 42 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const xFor = (i) => pad.left + (i / Math.max(1, combined.length - 1)) * plotW;
  const yFor = (val) => pad.top + ((100 - Math.min(100, Math.max(0, val))) / 100) * plotH;

  const splitIdx = Math.max(0, histSample.length - 1);
  const splitX = xFor(splitIdx);

  const histCpuPts = combined.slice(0, histSample.length).map((d, i) => [xFor(i), yFor(d.cpu)]);
  const histRamPts = combined.slice(0, histSample.length).map((d, i) => [xFor(i), yFor(d.ram)]);

  const fcStart = Math.max(0, histSample.length - 1);
  const fcSlice = combined.slice(fcStart);
  const fcCpuPts = fcSlice.map((d, idx) => [xFor(fcStart + idx), yFor(d.cpu)]);
  const fcRamPts = fcSlice.map((d, idx) => [xFor(fcStart + idx), yFor(d.ram)]);

  const activePoint = hoverIdx !== null ? combined[hoverIdx] : null;

  return (
    <div className="chart-wrap">
      <svg viewBox={`0 0 ${width} ${height}`} className="svg-chart">
        <defs>
          <linearGradient id="cpuAreaGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#10b981" stopOpacity="0.28" />
            <stop offset="100%" stopColor="#10b981" stopOpacity="0.01" />
          </linearGradient>
        </defs>

        {/* Horizontal grid lines */}
        {[0, 25, 50, 75, 100].map((tick) => {
          const y = yFor(tick);
          return (
            <g key={tick}>
              <line x1={pad.left} y1={y} x2={width - pad.right} y2={y} stroke="rgba(148,163,184,0.12)" strokeDasharray="3 3" />
              <text x={pad.left - 8} y={y + 4} textAnchor="end" fill="#94a3b8" fontSize="10">
                {tick}%
              </text>
            </g>
          );
        })}

        {/* Forecast background zone */}
        <rect
          x={splitX}
          y={pad.top}
          width={Math.max(0, width - pad.right - splitX)}
          height={plotH}
          fill="rgba(16, 185, 129, 0.05)"
        />
        <line x1={splitX} y1={pad.top} x2={splitX} y2={pad.top + plotH} stroke="#34d399" strokeDasharray="4 4" strokeWidth="1.2" />
        <text x={splitX + 6} y={pad.top + 12} fill="#6ee7b7" fontSize="10" fontWeight="600">
          ML 24h Forecast →
        </text>

        {/* Historical CPU area */}
        {histCpuPts.length > 1 && (
          <path
            d={`${buildPath(histCpuPts)} L ${histCpuPts[histCpuPts.length - 1][0]} ${pad.top + plotH} L ${histCpuPts[0][0]} ${pad.top + plotH} Z`}
            fill="url(#cpuAreaGrad)"
          />
        )}

        {/* Lines */}
        <path d={buildPath(histCpuPts)} fill="none" stroke="#10b981" strokeWidth="2.2" />
        <path d={buildPath(histRamPts)} fill="none" stroke="#38bdf8" strokeWidth="2" />

        <path d={buildPath(fcCpuPts)} fill="none" stroke="#34d399" strokeWidth="2.2" strokeDasharray="6 4" />
        <path d={buildPath(fcRamPts)} fill="none" stroke="#7dd3fc" strokeWidth="2" strokeDasharray="5 4" />

        {/* X-axis sample labels */}
        {combined.map((pt, i) => {
          if (i % 12 !== 0 && i !== combined.length - 1) return null;
          return (
            <text key={i} x={xFor(i)} y={height - 10} textAnchor="middle" fill="#94a3b8" fontSize="10">
              {pt.label}
            </text>
          );
        })}

        {/* Hover vertical indicator */}
        {hoverIdx !== null && (
          <g>
            <line
              x1={xFor(hoverIdx)}
              y1={pad.top}
              x2={xFor(hoverIdx)}
              y2={pad.top + plotH}
              stroke="rgba(255,255,255,0.3)"
              strokeWidth="1"
            />
            <circle cx={xFor(hoverIdx)} cy={yFor(activePoint.cpu)} r="4.5" fill="#10b981" stroke="#ffffff" strokeWidth="1.5" />
            <circle cx={xFor(hoverIdx)} cy={yFor(activePoint.ram)} r="4" fill="#38bdf8" stroke="#ffffff" strokeWidth="1.5" />
          </g>
        )}

        {/* Invisible hover targets */}
        {combined.map((_, i) => (
          <rect
            key={`hit-${i}`}
            x={xFor(i) - plotW / combined.length / 2}
            y={pad.top}
            width={Math.max(4, plotW / combined.length)}
            height={plotH}
            fill="transparent"
            onMouseEnter={() => setHoverIdx(i)}
            onMouseLeave={() => setHoverIdx(null)}
          />
        ))}
      </svg>

      <div className="chart-footer">
        <div className="chart-legend">
          <span className="legend-item"><i className="dot" style={{ background: '#10b981' }} /> CPU % (Observed)</span>
          <span className="legend-item"><i className="dot" style={{ background: '#34d399', border: '1px dashed #fff' }} /> ML Predicted CPU</span>
          <span className="legend-item"><i className="dot" style={{ background: '#38bdf8' }} /> RAM % (Observed)</span>
          <span className="legend-item"><i className="dot" style={{ background: '#7dd3fc' }} /> ML Predicted RAM</span>
        </div>
        {activePoint ? (
          <div className="chart-readout mono">
            <span>{activePoint.isForecast ? 'ML Forecast' : 'Observed'} ({activePoint.label}):</span>
            <strong style={{ color: '#34d399' }}>CPU {activePoint.cpu}%</strong>
            <strong style={{ color: '#38bdf8' }}>RAM {activePoint.ram}%</strong>
          </div>
        ) : (
          <div className="chart-readout muted">Hover chart to inspect hourly telemetry &amp; ML predictions</div>
        )}
      </div>
    </div>
  );
}

export function CostForecastChart({ history = [], forecast = [] }) {
  const [hoverIdx, setHoverIdx] = useState(null);

  const combined = [
    ...history.map((d) => ({
      date: d.date,
      actual: d.total_cost,
      expected: d.expected_cost,
      isAnomaly: d.is_anomaly,
      isForecast: false,
    })),
    ...forecast.map((d) => ({
      date: d.date,
      baseline: d.baseline_forecast,
      optimized: d.optimized_forecast,
      upper: d.upper_band,
      lower: d.lower_band,
      isForecast: true,
    })),
  ];

  if (!combined.length) {
    return <div className="empty-chart">No billing history available</div>;
  }

  const allVals = combined.flatMap((d) =>
    [d.actual, d.baseline, d.optimized, d.upper].filter((v) => typeof v === 'number')
  );
  const maxVal = Math.max(100, Math.ceil(Math.max(...allVals) * 1.12));

  const width = 760;
  const height = 260;
  const pad = { top: 20, right: 18, bottom: 34, left: 50 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const xFor = (i) => pad.left + (i / Math.max(1, combined.length - 1)) * plotW;
  const yFor = (val) => pad.top + ((maxVal - val) / maxVal) * plotH;

  const splitIdx = Math.max(0, history.length - 1);
  const splitX = xFor(splitIdx);

  const histPts = history.map((d, i) => [xFor(i), yFor(d.total_cost)]);
  const fcSlice = combined.slice(splitIdx);
  const baseFcPts = fcSlice.map((d, idx) => [
    xFor(splitIdx + idx),
    yFor(d.isForecast ? d.baseline : d.actual),
  ]);
  const optFcPts = fcSlice.map((d, idx) => [
    xFor(splitIdx + idx),
    yFor(d.isForecast ? d.optimized : d.actual),
  ]);

  const active = hoverIdx !== null ? combined[hoverIdx] : null;

  return (
    <div className="chart-wrap">
      <svg viewBox={`0 0 ${width} ${height}`} className="svg-chart">
        {[0, 0.25, 0.5, 0.75, 1].map((ratio) => {
          const val = Math.round(maxVal * ratio);
          const y = yFor(val);
          return (
            <g key={ratio}>
              <line x1={pad.left} y1={y} x2={width - pad.right} y2={y} stroke="rgba(148,163,184,0.12)" strokeDasharray="3 3" />
              <text x={pad.left - 8} y={y + 4} textAnchor="end" fill="#94a3b8" fontSize="10">
                ${val}
              </text>
            </g>
          );
        })}

        <rect x={splitX} y={pad.top} width={Math.max(0, width - pad.right - splitX)} height={plotH} fill="rgba(16,185,129,0.05)" />
        <line x1={splitX} y1={pad.top} x2={splitX} y2={pad.top + plotH} stroke="#34d399" strokeDasharray="4 4" strokeWidth="1.2" />
        <text x={splitX + 6} y={pad.top + 12} fill="#6ee7b7" fontSize="10" fontWeight="600">
          30d ML Spend Forecast →
        </text>

        {/* Savings wedge between baseline and optimized forecast */}
        {baseFcPts.length > 1 && optFcPts.length > 1 && (
          <path
            d={`${buildPath(baseFcPts)} ${[...optFcPts].reverse().map((p) => `L ${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(' ')} Z`}
            fill="rgba(16, 185, 129, 0.16)"
          />
        )}

        <path d={buildPath(histPts)} fill="none" stroke="#e2e8f0" strokeWidth="2.2" />
        <path d={buildPath(baseFcPts)} fill="none" stroke="#fbbf24" strokeWidth="2" strokeDasharray="5 4" />
        <path d={buildPath(optFcPts)} fill="none" stroke="#10b981" strokeWidth="2.4" />

        {/* Anomaly markers */}
        {history.map((d, i) =>
          d.is_anomaly ? (
            <g key={`anom-${d.date}`}>
              <circle cx={xFor(i)} cy={yFor(d.total_cost)} r="7" fill="rgba(248,113,113,0.28)" />
              <circle cx={xFor(i)} cy={yFor(d.total_cost)} r="4" fill="#f87171" stroke="#fff" strokeWidth="1.4" />
            </g>
          ) : null
        )}

        {combined.map((pt, i) => {
          if (i % 10 !== 0 && i !== combined.length - 1) return null;
          return (
            <text key={pt.date} x={xFor(i)} y={height - 10} textAnchor="middle" fill="#94a3b8" fontSize="10">
              {pt.date.slice(5)}
            </text>
          );
        })}

        {hoverIdx !== null && (
          <line
            x1={xFor(hoverIdx)}
            y1={pad.top}
            x2={xFor(hoverIdx)}
            y2={pad.top + plotH}
            stroke="rgba(255,255,255,0.3)"
            strokeWidth="1"
          />
        )}

        {combined.map((_, i) => (
          <rect
            key={`hit-cost-${i}`}
            x={xFor(i) - plotW / combined.length / 2}
            y={pad.top}
            width={Math.max(4, plotW / combined.length)}
            height={plotH}
            fill="transparent"
            onMouseEnter={() => setHoverIdx(i)}
            onMouseLeave={() => setHoverIdx(null)}
          />
        ))}
      </svg>

      <div className="chart-footer">
        <div className="chart-legend">
          <span className="legend-item"><i className="dot" style={{ background: '#e2e8f0' }} /> Historical Daily Spend</span>
          <span className="legend-item"><i className="dot" style={{ background: '#f87171' }} /> Detected Anomaly</span>
          <span className="legend-item"><i className="dot" style={{ background: '#fbbf24' }} /> Baseline Forecast</span>
          <span className="legend-item"><i className="dot" style={{ background: '#10b981' }} /> Optimized Forecast</span>
        </div>
        {active ? (
          <div className="chart-readout mono">
            <span>{active.date}:</span>
            {active.isForecast ? (
              <>
                <strong style={{ color: '#fbbf24' }}>Baseline ${active.baseline}/d</strong>
                <strong style={{ color: '#34d399' }}>Optimized ${active.optimized}/d</strong>
              </>
            ) : (
              <>
                <strong>Actual ${active.actual}/d</strong>
                {active.isAnomaly && <strong style={{ color: '#f87171' }}>ANOMALY SPIKE</strong>}
              </>
            )}
          </div>
        ) : (
          <div className="chart-readout muted">Shaded green area = projected savings after optimization</div>
        )}
      </div>
    </div>
  );
}

export function BreakdownBars({ items = [], accent = '#10b981' }) {
  if (!items.length) return null;
  return (
    <div className="breakdown-list">
      {items.map((item) => (
        <div key={item.name} className="breakdown-row">
          <div className="breakdown-meta">
            <span>{item.name}</span>
            <span className="mono">
              ${item.monthly_cost.toFixed(2)}/mo <small>({item.share_pct}%)</small>
            </span>
          </div>
          <div className="progress-track">
            <div
              className="progress-fill"
              style={{
                width: `${Math.min(100, Math.max(4, item.share_pct))}%`,
                background: accent,
              }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}

export function ScenarioComparisonChart({ scenarios = [] }) {
  if (!scenarios.length) return null;
  const maxCost = Math.max(100, ...scenarios.map((s) => s.monthly_cost));

  return (
    <div className="scenario-bars">
      {scenarios.map((sc) => {
        const pct = Math.round((sc.monthly_cost / maxCost) * 100);
        const color = sc.scenario === 'Low' ? '#34d399' : sc.scenario === 'Normal' ? '#10b981' : '#fbbf24';
        return (
          <div key={sc.scenario} className="scenario-bar-card">
            <div className="scenario-bar-top">
              <strong>{sc.scenario} Load ({sc.traffic_multiplier}x)</strong>
              <span className="mono" style={{ color }}>${sc.monthly_cost.toFixed(2)}/mo</span>
            </div>
            <div className="progress-track lg">
              <div className="progress-fill" style={{ width: `${pct}%`, background: color }} />
            </div>
            <div className="scenario-bar-sub">
              <span>Required: {sc.total_vcpu_required} vCPU</span>
              <span className="mono">${sc.annual_cost.toFixed(0)}/yr</span>
            </div>
          </div>
        );
      })}
    </div>
  );
}
