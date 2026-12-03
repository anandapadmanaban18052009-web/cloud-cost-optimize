import { AlertIcon, ArrowRightIcon, CloudIcon, LockIcon } from './Icons';

export default function AlertsAndIntegrationsTab({
  alerts,
  anomalies,
  integrations,
  onNavigateTab,
}) {
  return (
    <div className="tab-stack">
      <section className="card">
        <div className="card-header">
          <div>
            <h3>
              <AlertIcon size={17} /> Smart Alerts Center
            </h3>
            <p className="card-sub">
              Automated notifications for unusual spend spikes, idle resources, and ML-predicted capacity shortages
            </p>
          </div>
          <button className="btn-primary btn-sm" onClick={() => onNavigateTab('recommendations')}>
            Open Optimization Queue <ArrowRightIcon size={14} />
          </button>
        </div>

        <div className="alerts-list">
          {alerts.map((al) => (
            <div key={al.alert_id} className={`alert-card severity-${al.severity}`}>
              <div className="alert-top">
                <div className="rec-tags">
                  <span className="mono">{al.alert_id}</span>
                  <span className={`badge ${al.severity === 'critical' ? 'badge-red' : 'badge-amber'}`}>
                    {al.severity.toUpperCase()}
                  </span>
                  <span className="badge badge-slate">{al.category.replace('_', ' ')}</span>
                </div>
                <span className="mono cell-sub">{al.metric}</span>
              </div>
              <h4>{al.title}</h4>
              <p>{al.message}</p>
              <div className="alert-action">
                <span>Recommended Action:</span>
                <strong className="green-text">{al.recommended_action}</strong>
              </div>
            </div>
          ))}
        </div>
      </section>

      <div className="charts-grid">
        <section className="card">
          <div className="card-header">
            <div>
              <h3>Detected Cost Anomalies (IsolationForest + Z-Score)</h3>
              <p className="card-sub">Days where simulated cloud spend deviated sharply from the 7-day rolling baseline</p>
            </div>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Actual vs Expected</th>
                  <th>Spike %</th>
                  <th>Z-Score</th>
                  <th>Root Cause</th>
                </tr>
              </thead>
              <tbody>
                {anomalies.map((a) => (
                  <tr key={a.date}>
                    <td className="mono">{a.date}</td>
                    <td className="mono">
                      <strong className="danger-text">${a.actual_cost.toFixed(2)}</strong> vs ${a.expected_cost.toFixed(2)}
                    </td>
                    <td className="mono danger-text">+{a.spike_pct}%</td>
                    <td className="mono">{a.z_score}</td>
                    <td className="cell-sub">{a.root_cause}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="card">
          <div className="card-header">
            <div>
              <h3>
                <CloudIcon size={17} /> Data Source &amp; Future AWS Integration
              </h3>
              <p className="card-sub">
                Clear separation between Simulated Sandbox Telemetry and future live AWS CloudWatch / Cost Explorer connectors
              </p>
            </div>
          </div>

          <div className="connector-list">
            {(integrations?.connectors || []).map((conn) => (
              <div key={conn.id} className="connector-item">
                <div className="connector-top">
                  <strong>{conn.name}</strong>
                  <span className={`badge ${conn.data_mode === 'LOCKED' ? 'badge-amber' : 'badge-cyan'}`}>
                    {conn.data_mode === 'LOCKED' && <LockIcon size={12} />} {conn.status}
                  </span>
                </div>
                <div className="connector-metrics mono">
                  {conn.metrics.join(' · ')}
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}
