"""FastAPI backend for Smart Cloud Cost Guardian."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .assistant import answer_cost_question
from .catalog import list_catalog
from .ml_engine import CloudGuardianEngine

app = FastAPI(
    title="Smart Cloud Cost Guardian API",
    description="AI-Powered Cloud Cost Optimization System (Simulated Telemetry + ML Forecasting)",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

engine = CloudGuardianEngine()


class DecisionRequest(BaseModel):
    decision: str = Field(..., pattern="^(approve|reject|reset)$")
    admin_name: str = Field(..., min_length=2, max_length=80)
    comment: str = Field(default="", max_length=300)
    confirm_guard: bool = Field(default=False)


class WhatIfRequest(BaseModel):
    workload_level: str = Field(default="normal", pattern="^(low|normal|high)$")
    traffic_multiplier: float | None = Field(default=None, ge=0.2, le=4.0)
    auto_scaling_enabled: bool = True
    apply_rightsizing: bool = True


class AssistantRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)


@app.get("/api/health")
def health_check() -> dict:
    return {
        "status": "ok",
        "service": "Smart Cloud Cost Guardian",
        "data_mode": "SIMULATED",
        "ml_models": engine.model_metadata,
    }


@app.get("/api/overview")
def get_overview() -> dict:
    return engine.get_overview()


@app.get("/api/servers")
def list_servers() -> dict:
    return {
        "servers": engine.server_summaries,
        "catalog": list_catalog(),
        "data_source": "SIMULATED",
    }


@app.get("/api/servers/{server_id}/metrics")
def get_server_metrics(server_id: str, hours: int = Query(default=72, ge=12, le=336)) -> dict:
    try:
        return engine.get_server_metrics(server_id=server_id, hours=hours)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/predictions")
def get_predictions(server_id: str = Query(default="fleet"), hours: int = Query(default=72, ge=12, le=336)) -> dict:
    try:
        metrics = engine.get_server_metrics(server_id=server_id, hours=hours)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        **metrics,
        "demand_periods": engine.demand_periods,
        "model_metadata": engine.model_metadata,
    }


@app.get("/api/costs/forecast")
def get_costs_forecast() -> dict:
    return engine.get_cost_analysis()


@app.get("/api/recommendations")
def get_recommendations() -> dict:
    return {
        "recommendations": engine.recommendations,
        "savings": engine.get_savings_summary(),
        "audit_log": engine.audit_log,
        "governance": {
            "requires_admin_approval": True,
            "real_cloud_execution_enabled": False,
            "note": "Approvals update the simulation sandbox only. Real AWS EC2/RDS changes require live IAM integration + Admin sign-off.",
        },
        "data_source": "SIMULATED",
    }


@app.post("/api/recommendations/{rec_id}/decision")
def decide_recommendation(rec_id: str, payload: DecisionRequest) -> dict:
    try:
        return engine.apply_admin_decision(
            rec_id=rec_id,
            decision=payload.decision,
            admin_name=payload.admin_name,
            comment=payload.comment,
            confirm_guard=payload.confirm_guard,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/simulation/reset")
def reset_simulation() -> dict:
    global engine
    engine = CloudGuardianEngine()
    return {"status": "reset", "overview": engine.get_overview()}


@app.get("/api/alerts")
def get_alerts() -> dict:
    return {
        "alerts": engine.alerts,
        "total": len(engine.alerts),
        "data_source": "SIMULATED",
    }


@app.post("/api/simulator/what-if")
def run_what_if(payload: WhatIfRequest) -> dict:
    try:
        return engine.simulate_what_if(
            workload_level=payload.workload_level,
            traffic_multiplier=payload.traffic_multiplier,
            auto_scaling_enabled=payload.auto_scaling_enabled,
            apply_rightsizing=payload.apply_rightsizing,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/assistant/chat")
def assistant_chat(payload: AssistantRequest) -> dict:
    return answer_cost_question(engine, payload.question)


@app.get("/api/integrations")
def get_integrations() -> dict:
    return {
        "active_provider": "SimulatedCloudProvider",
        "is_simulated": True,
        "connectors": [
            {
                "id": "aws-cloudwatch",
                "name": "AWS CloudWatch Metrics",
                "status": "Simulated Mode (Ready for IAM Role)",
                "metrics": ["CPUUtilization", "MemoryUtilization (CWAgent)", "NetworkIn/Out", "DiskRead/WriteOps"],
                "data_mode": "SIMULATED",
            },
            {
                "id": "aws-cost-explorer",
                "name": "AWS Cost Explorer & Billing",
                "status": "Simulated Mode (Ready for Read-Only Billing Policy)",
                "metrics": ["GetCostAndUsage", "GetCostForecast", "RightsizeRecommendations"],
                "data_mode": "SIMULATED",
            },
            {
                "id": "aws-compute-optimizer",
                "name": "AWS Execution Guardrail (EC2 / RDS)",
                "status": "Locked — Requires Administrator Approval",
                "metrics": ["ModifyInstanceAttribute", "StopInstances", "AutoScalingSchedule"],
                "data_mode": "LOCKED",
            },
        ],
    }
