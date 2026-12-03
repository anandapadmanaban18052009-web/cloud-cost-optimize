import { useEffect, useState } from 'react';
import { api } from '../api';
import { ScenarioComparisonChart } from './Charts';
import { SlidersIcon } from './Icons';

export default function SimulatorTab() {
  const [workloadLevel, setWorkloadLevel] = useState('normal');
  const [trafficMultiplier, setTrafficMultiplier] = useState(1.0);
  const [autoScaling, setAutoScaling] = useState(true);
  const [applyRightsizing, setApplyRightsizing] = useState(true);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  const runSimulation = async (lvl, mult, autoSc, rightsize) => {
    setLoading(true);
    try {
      const data = await api.runWhatIf({
        workload_level: lvl,
        traffic_multiplier: mult,
        auto_scaling_enabled: autoSc,
        apply_rightsizing: rightsize,
      });
      setResult(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    api
      .runWhatIf({
        workload_level: 'normal',
        traffic_multiplier: 1.0,
        auto_scaling_enabled: true,
        apply_rightsizing: true,
      })
      .then((data) => {
        if (active) setResult(data);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const handlePreset = (lvl) => {
    const map = { low: 0.55, normal: 1.0, high: 1.7 };
    const mult = map[lvl];
    setWorkloadLevel(lvl);
    setTrafficMultiplier(mult);
    runSimulation(lvl, mult, autoScaling, applyRightsizing);
  };

  const handleSlider = (val) => {
    const num = parseFloat(val);
    setTrafficMultiplier(num);
    const derived = num < 0.8 ? 'low' : num > 1.35 ? 'high' : 'normal';
    setWorkloadLevel(derived);
    runSimulation(derived, num, autoScaling, applyRightsizing);
  };

  const toggleAutoScale = () => {
    const next = !autoScaling;
    setAutoScaling(next);
    runSimulation(workloadLevel, trafficMultiplier, next, applyRightsizing);
  };

  const toggleRightsizing = () => {
    const next = !applyRightsizing;
    setApplyRightsizing(next);
    runSimulation(workloadLevel, trafficMultiplier, autoScaling, next);
  };

  return (
    <div className="tab-stack">
      <section className="card">
        <div className="card-header">
          <div>
            <h3>
              <SlidersIcon size={17} /> Interactive What-If Workload Simulator
            </h3>
            <p className="card-sub">
              Simulate Low, Normal, or High traffic workloads and compare required server capacity, SLA safety, and monthly/yearly costs
            </p>
          </div>
          {loading && <span className="badge badge-cyan">Simulating...</span>}
        </div>

        <div className="sim-controls-grid">
          <div className="sim-control-block">
            <label>1. Select Workload Scenario</label>
            <div className="preset-buttons">
              {[
                { id: 'low', title: 'Low Workload', desc: '0.55x off-peak / quiet season' },
                { id: 'normal', title: 'Normal Workload', desc: '1.00x baseline traffic' },
                { id: 'high', title: 'High Workload', desc: '1.70x surge / peak launch' },
              ].map((p) => (
                <button
                  key={p.id}
                  className={`preset-btn ${workloadLevel === p.id ? 'active' : ''}`}
                  onClick={() => handlePreset(p.id)}
                >
                  <strong>{p.title}</strong>
                  <small>{p.desc}</small>
                </button>
              ))}
            </div>
          </div>

          <div className="sim-control-block">
            <label htmlFor="traffic-mult">
              2. Fine-Tune Traffic Multiplier: <strong className="mono green-text">{trafficMultiplier.toFixed(2)}x</strong>
            </label>
            <input
              id="traffic-mult"
              type="range"
              min="0.3"
              max="3.0"
              step="0.05"
              value={trafficMultiplier}
              onChange={(e) => handleSlider(e.target.value)}
              className="range-slider"
            />
            <div className="sim-toggles">
              <label className="checkbox-row">
                <input type="checkbox" checked={applyRightsizing} onChange={toggleRightsizing} />
                <span>Apply AI Rightsizing &amp; Idle Parking</span>
              </label>
              <label className="checkbox-row">
                <input type="checkbox" checked={autoScaling} onChange={toggleAutoScale} />
                <span>Enable Scheduled Off-Peak Auto-Scaling</span>
              </label>
            </div>
          </div>
        </div>
      </section>

      {result && (
        <>
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-head"><span>Current Baseline Cost</span></div>
              <div className="kpi-value mono">${result.summary.current_monthly_cost.toFixed(2)}<small>/mo</small></div>
              <div className="kpi-sub">Current unoptimized fleet run-rate</div>
            </div>
            <div className="kpi-card kpi-highlight">
              <div className="kpi-head"><span>Simulated Monthly Cost</span></div>
              <div className="kpi-value mono green-text">${result.summary.simulated_monthly_cost.toFixed(2)}<small>/mo</small></div>
              <div className="kpi-sub mono">
                Delta: {result.summary.monthly_difference <= 0 ? '-' : '+'}${Math.abs(result.summary.monthly_difference).toFixed(2)}/mo (
                {result.summary.annual_difference <= 0 ? '-' : '+'}${Math.abs(result.summary.annual_difference).toFixed(0)}/yr)
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-head"><span>Active Nodes Required</span></div>
              <div className="kpi-value mono">{result.summary.total_nodes_required} <small>nodes</small></div>
              <div className="kpi-sub">Dynamically sized from ML peak demand</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-head"><span>Application SLA Status</span></div>
              <div className={`kpi-value ${result.summary.sla_warnings.length ? 'amber-text' : 'green-text'}`} style={{ fontSize: '1.25rem' }}>
                {result.summary.sla_status}
              </div>
              <div className="kpi-sub">
                {result.summary.sla_warnings.length
                  ? result.summary.sla_warnings[0]
                  : 'All workloads remain below 75% target peak'}
              </div>
            </div>
          </div>

          <div className="charts-grid">
            <section className="card">
              <div className="card-header">
                <h3>Low vs. Normal vs. High Workload Cost Comparison</h3>
              </div>
              <ScenarioComparisonChart scenarios={result.preset_comparison} />
            </section>

            <section className="card">
              <div className="card-header">
                <div>
                  <h3>Simulated Fleet Sizing Plan ({result.inputs.workload_level.toUpperCase()} · {result.inputs.traffic_multiplier}x)</h3>
                  <p className="card-sub">Per-server instance &amp; node count adjustments under simulated load</p>
                </div>
              </div>
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Server</th>
                      <th>Current → Simulated</th>
                      <th>Peak CPU</th>
                      <th>Monthly Delta</th>
                      <th>Action Note</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.server_plans.map((plan) => (
                      <tr key={plan.server_id}>
                        <td>
                          <div className="cell-main">{plan.server_name}</div>
                          <div className="cell-sub">{plan.environment}</div>
                        </td>
                        <td className="mono">
                          {plan.current_instance} → <strong className="green-text">{plan.simulated_instance}</strong>
                        </td>
                        <td className="mono">{plan.simulated_peak_cpu_pct}%</td>
                        <td className={`mono ${plan.monthly_delta <= 0 ? 'green-text' : 'amber-text'}`}>
                          {plan.monthly_delta <= 0 ? '-' : '+'}${Math.abs(plan.monthly_delta).toFixed(2)}
                        </td>
                        <td className="cell-sub">{plan.note}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </div>
        </>
      )}
    </div>
  );
}
