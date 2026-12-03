# Smart Cloud Cost Guardian – AI-Powered Cloud Cost Optimization System

A full-stack prototype combining cloud cost analytics, resource utilization monitoring, Scikit-learn ML demand & spend forecasting, anomaly detection, interactive What-If simulation, an AI Cost Assistant, and an Administrator Approval governance gate.

## Tech Stack
- **Frontend:** React + Vite (`frontend/`)
- **Backend:** Python + FastAPI (`backend/`)
- **Data & ML:** Pandas, NumPy, Scikit-learn (`RandomForestRegressor`, `Ridge`, `IsolationForest`)
- **Data Mode:** Deterministic **Simulated Cloud Telemetry** (`SIMULATED` badge) — ready for future AWS CloudWatch & AWS Cost Explorer integration without requiring paid AWS servers.

## Key Features
1. **Dashboard & Fleet Monitoring:** Track CPU, RAM, network Mbps, active vs. underutilized vs. idle servers, and service/environment cost breakdowns.
2. **ML Demand & Cost Forecasting:** 24-hour per-server & fleet CPU/RAM forecasts, automatic high-demand / low-demand window detection, 30-day baseline vs. optimized spend forecast, and IsolationForest cost anomaly detection.
3. **Optimization Comparison & Savings Dashboard:** Side-by-side current vs. recommended instance comparison, plain-English ML explanations, and estimated monthly/yearly savings.
4. **Administrator Approval Gate:** All optimization actions require explicit Administrator confirmation & audit logging before updating the sandbox state (real AWS execution remains locked).
5. **What-If Simulator:** Simulate Low, Normal, or High workloads (plus custom traffic multipliers & auto-scaling toggles) to compare server requirements, SLA safety, and costs.
6. **AI Cost Assistant & Smart Alerts:** Plain-English explanations of expenses, anomalies, idle resources, and capacity shortage alerts.

## Running Locally

### 1. Start the FastAPI Backend
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe backend.main:app --host 127.0.0.1 --port 8000
```

### 2. Start the React Frontend
```powershell
cd frontend
npm run dev
```
Open http://localhost:5173 in your browser (Vite proxies `/api` requests to `http://127.0.0.1:8000`).
