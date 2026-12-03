import {
  BreakdownBars,
  CostForecastChart,
  UtilizationForecastChart,
} from './Charts';
import {
  AlertIcon,
  ArrowRightIcon,
  CpuIcon,
  DollarIcon,
  ServerIcon,
  SparklesIcon,
  TrendingDownIcon,
} from './Icons';

function StatusBadge({ status }) {
  const map = {
    healthy: { label: 'Healthy', cls: 'badge-green' },
    underutilized: { label: 'Underutilized', cls: 'badge-amber' },
    idle: { label: 'Idle', cls: 'badge-red' },
    capacity_risk: { label: 'Capacity Risk', cls: 'badge-red' },
    hibernated: { label: 'Hibernated', cls: 'badge-cyan' },
  };
  const info = map[status] || { label: status, cls: 'badge-slate' };
  return <span className={`badge ${info.cls}`}>{info.label}</span>;
}

export default function OverviewTab({
  overview,
  servers,
  predictions,
  selectedMetricServer,
  onSelectMetricServer,
  costData,
  recommendations,
  onNavigateTab,
}) {
  const { kpis, savings, cost_by_environment, cost_by_service, demand_periods } = overview;
  const topPending = recommendations.filter((r) => r.status === 'pending_admin_approval').slice(0, 3);

  return (
    <div className="tab-stack">
      {/* Top 4 KPI Cards */}
      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-head">
            <span>Est. Monthly Cloud Spend</span>
            <span className="kpi-icon"><DollarIcon /></span>
          </div>
          <div className="kpi-value mono">${kpis.estimated_monthly_spend.toLocaleString()}</div>
          <div className="kpi-sub">
            Annual run-rate: <strong className="mono">${savings.current_annual_runrate.toLocaleString()}</strong>
          </div>
        </div>

        <div className="kpi-card kpi-highlight">
          <div className="kpi-head">
            <span>AI Estimated Savings</span>
            <span className="kpi-icon green"><TrendingDownIcon /></span>
          </div>
          <div className="kpi-value mono green-text">
            ${savings.total_estimated_monthly_savings.toLocaleString()}<small>/mo</small>
          </div>
          <div className="kpi-sub">
            <strong className="green-text mono">${savings.total_estimated_annual_savings.toLocaleString()}/yr</strong>
            {' '}({savings.optimization_potential_pct}% net reduction)
          </div>
        </div>

        <div className="kpi-card">
          <div className="kpi-head">
            <span>Fleet Utilization &amp; Idle Servers</span>
            <span className="kpi-icon"><CpuIcon /></span>
          </div>
          <div className="kpi-value mono">
            {kpis.avg_fleet_cpu_pct}% <small>CPU</small> · {kpis.avg_fleet_ram_pct}% <small>RAM</small>
          </div>
          <div className="kpi-sub">
            <span className="warn-text">{kpis.idle_servers} idle</span> ·{' '}
            <span>{kpis.underutilized_servers} underutilized</span> ·{' '}
            <span className="danger-text">{kpis.capacity_risk_servers} capacity risk</span>
          </div>
        </div>

        <div className="kpi-card">
          <div className="kpi-head">
            <span>Smart Alerts &amp; Approvals</span>
            <span className="kpi-icon amber"><AlertIcon /></span>
          </div>
          <div className="kpi-value mono">{kpis.active_alerts} <small>Alerts</small></div>
          <div className="kpi-sub">
            {kpis.pending_recommendations} optimization actions awaiting Admin approval
          </div>
        </div>
      </div>

      {/* Main Charts Row */}
      <div className="charts-grid">
        <section className="card">
          <div className="card-header">
            <div>
              <h3>CPU &amp; RAM Utilization + AI 24h Demand Prediction</h3>
              <p className="card-sub">
                Scikit-learn RandomForest forecast with peak ({demand_periods.peak_window_summary}) &amp; off-peak ({demand_periods.low_window_summary}) detection
              </p>
            </div>
            <select
              className="select-input"
              value={selectedMetricServer}
              onChange={(e) => onSelectMetricServer(e.target.value)}
              aria-label="Select server for utilization chart"
            >
              <option value="fleet">All Fleet (Average)</option>
              {servers.map((s) => (
                <option key={s.server_id} value={s.server_id}>
                  {s.name} ({s.instance_type})
                </option>
              ))}
            </select>
          </div>
          <UtilizationForecastChart
            history={predictions?.history || []}
            forecast={predictions?.forecast_24h || []}
          />
        </section>

        <section className="card">
          <div className="card-header">
            <div>
              <h3>30-Day Cost Forecast &amp; Anomaly Detection</h3>
              <p className="card-sub">
                IsolationForest detected <strong>{costData?.anomalies?.length || 0} spend anomalies</strong> · Projected 30d optimized spend:{' '}
                <strong className="green-text mono">${kpis.forecast_next_30d_optimized.toLocaleString()}</strong>
              </p>
            </div>
            <button className="btn-ghost btn-sm" onClick={() => onNavigateTab('alerts')}>
              Inspect Anomalies <ArrowRightIcon size={14} />
            </button>
          </div>
          <CostForecastChart
            history={costData?.daily_history_30d || []}
            forecast={costData?.forecast_30d || []}
          />
        </section>
      </div>

      {/* Cost Breakdown + AI Demand Periods */}
      <div className="three-col-grid">
        <section className="card">
          <div className="card-header">
            <h3>Cost Breakdown by Cloud Service</h3>
          </div>
          <BreakdownBars items={cost_by_service} accent="#10b981" />
        </section>

        <section className="card">
          <div className="card-header">
            <h3>Cost Breakdown by Environment</h3>
          </div>
          <BreakdownBars items={cost_by_environment} accent="#38bdf8" />
        </section>

        <section className="card demand-card">
          <div className="card-header">
            <h3>
              <SparklesIcon size={16} /> AI Demand &amp; Scaling Windows
            </h3>
          </div>
          <div className="demand-metrics">
            <div className="demand-box peak">
              <span className="demand-label">High-Demand Peak Window</span>
              <strong className="mono">{demand_periods.peak_window_summary}</strong>
              <small>Peak at {demand_periods.peak_hour} ({demand_periods.peak_fleet_cpu}% fleet CPU)</small>
            </div>
            <div className="demand-box low">
              <span className="demand-label">Low-Demand Scale-Down Window</span>
              <strong className="mono">{demand_periods.low_window_summary}</strong>
              <small>
                Trough at {demand_periods.trough_hour} ({demand_periods.trough_fleet_cpu}% CPU) ·{' '}
                {demand_periods.recommended_scale_down_hours}h/day ideal for auto-pause
              </small>
            </div>
            <div className="savings-mini-pill">
              <span>Approved Savings Applied:</span>
              <strong className="mono green-text">${savings.approved_monthly_savings.toFixed(2)}/mo</strong>
            </div>
          </div>
        </section>
      </div>

      {/* Bottom Row: Server Health Snapshot + Top Pending Recommendations */}
      <div className="charts-grid">
        <section className="card">
          <div className="card-header">
            <div>
              <h3><ServerIcon size={16} /> Active, Underutilized &amp; Idle Servers</h3>
              <p className="card-sub">Simulated EC2, EKS, and RDS nodes ranked by optimization urgency</p>
            </div>
            <button className="btn-ghost btn-sm" onClick={() => onNavigateTab('servers')}>
              View All {servers.length} <ArrowRightIcon size={14} />
            </button>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Server</th>
                  <th>Type</th>
                  <th>Avg CPU / RAM</th>
                  <th>24h ML Peak</th>
                  <th>Monthly Cost</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {servers.slice(0, 6).map((srv) => (
                  <tr key={srv.server_id}>
                    <td>
                      <div className="cell-main">{srv.name}</div>
                      <div className="cell-sub">{srv.environment} · {srv.region}</div>
                    </td>
                    <td className="mono">{srv.instance_type}</td>
                    <td className="mono">{srv.avg_cpu}% / {srv.avg_ram}%</td>
                    <td className="mono">{srv.predicted_peak_cpu_24h}% CPU</td>
                    <td className="mono">${srv.effective_monthly_cost.toFixed(2)}</td>
                    <td><StatusBadge status={srv.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="card">
          <div className="card-header">
            <div>
              <h3>Top Optimization Recommendations</h3>
              <p className="card-sub">Every change requires explicit Administrator Approval before applying</p>
            </div>
            <button className="btn-primary btn-sm" onClick={() => onNavigateTab('recommendations')}>
              Review &amp; Approve <ArrowRightIcon size={14} />
            </button>
          </div>
          <div className="rec-preview-list">
            {topPending.length === 0 ? (
              <div className="empty-box">All top recommendations have been reviewed!</div>
            ) : (
              topPending.map((rec) => (
                <div key={rec.rec_id} className="rec-preview-item">
                  <div className="rec-preview-top">
                    <span className={`badge ${rec.priority === 'critical' ? 'badge-red' : 'badge-green'}`}>
                      {rec.rec_id} · {rec.priority.toUpperCase()}
                    </span>
                    <span className={`mono ${rec.monthly_savings >= 0 ? 'green-text' : 'amber-text'}`}>
                      {rec.monthly_savings >= 0
                        ? `Save $${rec.monthly_savings.toFixed(2)}/mo`
                        : `+$${Math.abs(rec.monthly_savings).toFixed(2)}/mo (SLA Guard)`}
                    </span>
                  </div>
                  <div className="rec-preview-title">{rec.title}</div>
                  <div className="rec-preview-diff mono">
                    {rec.current_config.instance_type} → {rec.recommended_config.instance_type}
                  </div>
                </div>
              ))
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
