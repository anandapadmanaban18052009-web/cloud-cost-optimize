import { useMemo, useState } from 'react';
import { UtilizationForecastChart } from './Charts';
import { ServerIcon } from './Icons';

export default function ServersTab({
  servers,
  selectedMetricServer,
  onSelectMetricServer,
  predictions,
}) {
  const [filter, setFilter] = useState('all');
  const [search, setSearch] = useState('');

  const filtered = useMemo(() => {
    return servers.filter((s) => {
      const matchesStatus = filter === 'all' || s.status === filter;
      const q = search.trim().toLowerCase();
      const matchesQuery =
        !q ||
        s.name.toLowerCase().includes(q) ||
        s.instance_type.toLowerCase().includes(q) ||
        s.environment.toLowerCase().includes(q);
      return matchesStatus && matchesQuery;
    });
  }, [servers, filter, search]);

  const counts = useMemo(() => {
    return {
      all: servers.length,
      idle: servers.filter((s) => s.status === 'idle').length,
      underutilized: servers.filter((s) => s.status === 'underutilized').length,
      capacity_risk: servers.filter((s) => s.status === 'capacity_risk').length,
      healthy: servers.filter((s) => s.status === 'healthy').length,
    };
  }, [servers]);

  const activeServer = servers.find((s) => s.server_id === selectedMetricServer);

  return (
    <div className="tab-stack">
      <section className="card">
        <div className="card-header">
          <div>
            <h3>
              <ServerIcon size={17} /> Server Telemetry &amp; ML Utilization Forecast
            </h3>
            <p className="card-sub">
              Click any server row below to inspect its 48-hour observed CPU/RAM &amp; 24-hour RandomForest prediction
            </p>
          </div>
          <div className="pill-tag">
            Viewing: <strong className="mono">{activeServer ? activeServer.name : 'Fleet Average'}</strong>
          </div>
        </div>
        <UtilizationForecastChart
          history={predictions?.history || []}
          forecast={predictions?.forecast_24h || []}
        />
      </section>

      <section className="card">
        <div className="card-header wrap-gap">
          <div className="filter-pills">
            {[
              { id: 'all', label: `All (${counts.all})` },
              { id: 'idle', label: `Idle (${counts.idle})` },
              { id: 'underutilized', label: `Underutilized (${counts.underutilized})` },
              { id: 'capacity_risk', label: `Capacity Risk (${counts.capacity_risk})` },
              { id: 'healthy', label: `Healthy (${counts.healthy})` },
            ].map((pill) => (
              <button
                key={pill.id}
                className={`filter-pill ${filter === pill.id ? 'active' : ''}`}
                onClick={() => setFilter(pill.id)}
              >
                {pill.label}
              </button>
            ))}
          </div>

          <input
            type="search"
            className="text-input"
            placeholder="Filter by server, instance, environment..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>

        <div className="table-wrap">
          <table className="data-table interactive">
            <thead>
              <tr>
                <th>Server Name</th>
                <th>Instance / Specs</th>
                <th>CPU (Avg / p95)</th>
                <th>RAM (Avg / p95)</th>
                <th>Network</th>
                <th>ML 24h Peak CPU</th>
                <th>Idle Time</th>
                <th>Monthly Cost</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((srv) => {
                const isSelected = selectedMetricServer === srv.server_id;
                return (
                  <tr
                    key={srv.server_id}
                    className={isSelected ? 'row-selected' : ''}
                    onClick={() => onSelectMetricServer(srv.server_id)}
                  >
                    <td>
                      <div className="cell-main">{srv.name}</div>
                      <div className="cell-sub">{srv.environment} · {srv.service} · {srv.region}</div>
                    </td>
                    <td>
                      <div className="mono">{srv.instance_type}</div>
                      <div className="cell-sub">{srv.vcpu} vCPU · {srv.ram_gb} GB RAM</div>
                    </td>
                    <td className="mono">
                      <span className={srv.p95_cpu < 10 ? 'danger-text' : srv.p95_cpu > 80 ? 'amber-text' : ''}>
                        {srv.avg_cpu}%
                      </span>{' '}
                      <small className="muted">/ {srv.p95_cpu}%</small>
                    </td>
                    <td className="mono">
                      {srv.avg_ram}% <small className="muted">/ {srv.p95_ram}%</small>
                    </td>
                    <td className="mono">{srv.avg_network_mbps} Mbps</td>
                    <td className="mono">
                      <strong className={srv.predicted_peak_cpu_24h >= 82 ? 'danger-text' : 'green-text'}>
                        {srv.predicted_peak_cpu_24h}%
                      </strong>
                    </td>
                    <td className="mono">{srv.idle_time_pct}%</td>
                    <td className="mono">
                      ${srv.effective_monthly_cost.toFixed(2)}
                      {srv.anomaly_extra_monthly_cost > 0 && (
                        <div className="cell-sub danger-text">+${srv.anomaly_extra_monthly_cost.toFixed(0)} spike</div>
                      )}
                    </td>
                    <td>
                      <span
                        className={`badge ${
                          srv.status === 'healthy'
                            ? 'badge-green'
                            : srv.status === 'underutilized'
                              ? 'badge-amber'
                              : srv.status === 'hibernated'
                                ? 'badge-cyan'
                                : 'badge-red'
                        }`}
                      >
                        {srv.status.replace('_', ' ')}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
