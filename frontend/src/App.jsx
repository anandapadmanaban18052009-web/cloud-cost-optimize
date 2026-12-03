import { useCallback, useEffect, useState } from 'react';
import { api } from './api';
import AlertsAndIntegrationsTab from './components/AlertsAndIntegrationsTab';
import AssistantPanel from './components/AssistantPanel';
import {
  AlertIcon,
  ChatIcon,
  CloudIcon,
  LockIcon,
  ServerIcon,
  ShieldIcon,
  SlidersIcon,
  SparklesIcon,
  TrendingDownIcon,
} from './components/Icons';
import OverviewTab from './components/OverviewTab';
import RecommendationsTab from './components/RecommendationsTab';
import ServersTab from './components/ServersTab';
import SimulatorTab from './components/SimulatorTab';
import './App.css';

const TABS = [
  { id: 'overview', label: 'Dashboard', icon: SparklesIcon },
  { id: 'servers', label: 'Servers & ML Demand', icon: ServerIcon },
  { id: 'recommendations', label: 'Savings & Approvals', icon: TrendingDownIcon },
  { id: 'simulator', label: 'What-If Simulator', icon: SlidersIcon },
  { id: 'alerts', label: 'Smart Alerts & AWS', icon: AlertIcon },
  { id: 'assistant', label: 'AI Cost Assistant', icon: ChatIcon },
];

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [overview, setOverview] = useState(null);
  const [servers, setServers] = useState([]);
  const [predictions, setPredictions] = useState(null);
  const [selectedMetricServer, setSelectedMetricServer] = useState('fleet');
  const [costData, setCostData] = useState(null);
  const [recData, setRecData] = useState({ recommendations: [], savings: null, audit_log: [] });
  const [alertsData, setAlertsData] = useState({ alerts: [] });
  const [integrations, setIntegrations] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [assistantDrawerOpen, setAssistantDrawerOpen] = useState(false);

  const fetchDashboard = useCallback(async (metricServer) => {
    const [ov, srv, pred, costs, recs, al, integ] = await Promise.all([
      api.getOverview(),
      api.getServers(),
      api.getPredictions(metricServer, 72),
      api.getCostsForecast(),
      api.getRecommendations(),
      api.getAlerts(),
      api.getIntegrations(),
    ]);
    setOverview(ov);
    setServers(srv.servers || []);
    setPredictions(pred);
    setCostData(costs);
    setRecData(recs);
    setAlertsData(al);
    setIntegrations(integ);
    setError('');
    setLoading(false);
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        await fetchDashboard('fleet');
      } catch (err) {
        if (active) {
          setError(err.message || 'Unable to connect to Smart Cloud Cost Guardian backend');
          setLoading(false);
        }
      }
    })();
    return () => {
      active = false;
    };
  }, [fetchDashboard]);

  const loadAllData = useCallback(
    async (metricServer = 'fleet') => {
      try {
        await fetchDashboard(metricServer);
      } catch (err) {
        setError(err.message || 'Unable to connect to Smart Cloud Cost Guardian backend');
        setLoading(false);
      }
    },
    [fetchDashboard]
  );

  const handleSelectMetricServer = async (serverId) => {
    setSelectedMetricServer(serverId);
    try {
      const pred = await api.getPredictions(serverId, 72);
      setPredictions(pred);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDecision = async (recId, payload) => {
    await api.decideRecommendation(recId, payload);
    await loadAllData(selectedMetricServer);
  };

  const handleResetSimulation = async () => {
    await api.resetSimulation();
    await loadAllData(selectedMetricServer);
  };

  if (loading && !overview) {
    return (
      <div className="boot-screen">
        <ShieldIcon size={40} className="green-text" />
        <h2>Initializing Smart Cloud Cost Guardian...</h2>
        <p>Training Scikit-learn demand &amp; anomaly models on simulated telemetry</p>
      </div>
    );
  }

  return (
    <div className="app-shell">
      {/* Top Bar */}
      <header className="topbar">
        <div className="brand">
          <div className="brand-logo">
            <ShieldIcon size={22} />
          </div>
          <div>
            <div className="brand-title">Smart Cloud Cost Guardian</div>
            <div className="brand-sub">AI-Powered Cloud Cost Optimization System</div>
          </div>
        </div>

        <div className="topbar-badges">
          <div className="sim-pill" title="All metrics and billing data are locally simulated — zero paid AWS charges">
            <CloudIcon size={15} />
            <span>SIMULATED DATA MODE</span>
          </div>
          <div className="guard-pill" title="Real cloud resource changes require explicit Administrator Approval">
            <LockIcon size={14} />
            <span>Admin Approval Gate: Active</span>
          </div>
          <button
            className="btn-primary btn-sm"
            onClick={() => setAssistantDrawerOpen((v) => !v)}
          >
            <ChatIcon size={15} /> AI Assistant
          </button>
        </div>
      </header>

      {/* Navigation Tabs */}
      <nav className="nav-tabs" aria-label="Main sections">
        {TABS.map((tab) => {
          const Icon = tab.icon;
          const badgeCount =
            tab.id === 'recommendations'
              ? overview?.kpis?.pending_recommendations
              : tab.id === 'alerts'
                ? alertsData?.alerts?.length
                : null;
          return (
            <button
              key={tab.id}
              className={`nav-tab ${activeTab === tab.id ? 'active' : ''}`}
              onClick={() => setActiveTab(tab.id)}
            >
              <Icon size={16} />
              <span>{tab.label}</span>
              {badgeCount > 0 && <span className="nav-badge">{badgeCount}</span>}
            </button>
          );
        })}
      </nav>

      {/* Error Notice */}
      {error && (
        <div className="error-banner container-error">
          <strong>Backend Connection Issue:</strong> {error}
          <button className="btn-ghost btn-sm" onClick={() => loadAllData(selectedMetricServer)}>
            Retry
          </button>
        </div>
      )}

      {/* Main Content */}
      <main className="main-content">
        {activeTab === 'overview' && overview && (
          <OverviewTab
            overview={overview}
            servers={servers}
            predictions={predictions}
            selectedMetricServer={selectedMetricServer}
            onSelectMetricServer={handleSelectMetricServer}
            costData={costData}
            recommendations={recData.recommendations}
            onNavigateTab={setActiveTab}
          />
        )}

        {activeTab === 'servers' && (
          <ServersTab
            servers={servers}
            selectedMetricServer={selectedMetricServer}
            onSelectMetricServer={handleSelectMetricServer}
            predictions={predictions}
          />
        )}

        {activeTab === 'recommendations' && recData.savings && (
          <RecommendationsTab
            recommendations={recData.recommendations}
            savings={recData.savings}
            auditLog={recData.audit_log || []}
            onDecision={handleDecision}
            onResetSimulation={handleResetSimulation}
          />
        )}

        {activeTab === 'simulator' && <SimulatorTab />}

        {activeTab === 'alerts' && (
          <AlertsAndIntegrationsTab
            alerts={alertsData.alerts || []}
            anomalies={costData?.anomalies || []}
            integrations={integrations}
            onNavigateTab={setActiveTab}
          />
        )}

        {activeTab === 'assistant' && <AssistantPanel />}
      </main>

      {/* Floating Quick AI Assistant Drawer */}
      {assistantDrawerOpen && activeTab !== 'assistant' && (
        <div className="assistant-drawer">
          <div className="drawer-close-bar">
            <span>Quick AI Cost Assistant</span>
            <button className="btn-ghost btn-sm" onClick={() => setAssistantDrawerOpen(false)}>
              Minimize
            </button>
          </div>
          <AssistantPanel compact />
        </div>
      )}

      <footer className="app-footer">
        <span>
          Smart Cloud Cost Guardian · Dark Navy &amp; Emerald Edition ·{' '}
          <strong>Simulated Cloud Telemetry</strong> (Future AWS CloudWatch &amp; Cost Explorer Ready)
        </span>
      </footer>
    </div>
  );
}
