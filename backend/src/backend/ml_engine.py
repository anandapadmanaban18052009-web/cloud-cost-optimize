"""Machine Learning & Cloud Cost Optimization Engine (Pandas + Scikit-learn)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sklearn.linear_model import Ridge

from .catalog import INSTANCE_CATALOG, InstanceSpec
from .simulator import generate_simulated_datasets


class CloudGuardianEngine:
    """Runs ML demand forecasting, anomaly detection, rightsizing, and What-If simulation."""

    def __init__(self) -> None:
        self.servers_df, self.telemetry_df, self.billing_df = generate_simulated_datasets(seed=42)
        self.server_forecasts: dict[str, list[dict[str, Any]]] = {}
        self.fleet_forecast_24h: list[dict[str, Any]] = []
        self.demand_periods: dict[str, Any] = {}
        self.cost_forecast_30d: list[dict[str, Any]] = []
        self.anomalies: list[dict[str, Any]] = []
        self.server_summaries: list[dict[str, Any]] = []
        self.recommendations: list[dict[str, Any]] = []
        self.alerts: list[dict[str, Any]] = []
        self.audit_log: list[dict[str, Any]] = []
        self.model_metadata: dict[str, Any] = {}

        self._run_full_pipeline()

    def _run_full_pipeline(self) -> None:
        self._train_and_predict_utilization()
        self._detect_cost_anomalies()
        self._summarize_servers()
        self._generate_recommendations()
        self._forecast_costs_30d()
        self._generate_smart_alerts()

    # ------------------------------------------------------------------
    # 1. ML CPU & RAM Demand Forecasting (RandomForestRegressor)
    # ------------------------------------------------------------------
    def _build_lag_features(self, df: pd.DataFrame) -> pd.DataFrame:
        work = df.sort_values("timestamp").copy()
        work["hour"] = work["timestamp"].dt.hour
        work["dow"] = work["timestamp"].dt.dayofweek
        work["is_weekend"] = (work["dow"] >= 5).astype(int)
        work["hour_sin"] = np.sin(2 * np.pi * work["hour"] / 24.0)
        work["hour_cos"] = np.cos(2 * np.pi * work["hour"] / 24.0)
        work["cpu_lag_1"] = work["cpu_pct"].shift(1)
        work["cpu_lag_24"] = work["cpu_pct"].shift(24)
        work["cpu_roll_6"] = work["cpu_pct"].rolling(6).mean()
        work["ram_lag_1"] = work["ram_pct"].shift(1)
        work["ram_lag_24"] = work["ram_pct"].shift(24)
        work["ram_roll_6"] = work["ram_pct"].rolling(6).mean()
        return work.dropna().reset_index(drop=True)

    def _train_and_predict_utilization(self) -> None:
        cpu_feature_cols = ["hour_sin", "hour_cos", "dow", "is_weekend", "cpu_lag_1", "cpu_lag_24", "cpu_roll_6"]
        ram_feature_cols = ["hour_sin", "hour_cos", "dow", "is_weekend", "ram_lag_1", "ram_lag_24", "ram_roll_6"]

        self.server_forecasts = {}
        horizon = 24
        fleet_hourly_accum: dict[int, dict[str, list[float]]] = {
            h: {"cpu": [], "ram": [], "cpu_upper": [], "ram_upper": []} for h in range(horizon)
        }
        forecast_timestamps: list[datetime] = []

        for server_id, group in self.telemetry_df.groupby("server_id"):
            group = group.sort_values("timestamp").reset_index(drop=True)
            feat_df = self._build_lag_features(group)

            rf_cpu = RandomForestRegressor(n_estimators=36, max_depth=8, random_state=42)
            rf_cpu.fit(feat_df[cpu_feature_cols].to_numpy(), feat_df["cpu_pct"].to_numpy())

            rf_ram = RandomForestRegressor(n_estimators=36, max_depth=8, random_state=42)
            rf_ram.fit(feat_df[ram_feature_cols].to_numpy(), feat_df["ram_pct"].to_numpy())

            cpu_hist = list(group["cpu_pct"].tail(24).values)
            ram_hist = list(group["ram_pct"].tail(24).values)
            last_ts = group["timestamp"].iloc[-1]

            preds: list[dict[str, Any]] = []
            for step in range(1, horizon + 1):
                next_ts = last_ts + timedelta(hours=step)
                if len(forecast_timestamps) < horizon:
                    forecast_timestamps.append(next_ts)

                hour = next_ts.hour
                dow = next_ts.weekday()
                is_wknd = 1 if dow >= 5 else 0
                h_sin = float(np.sin(2 * np.pi * hour / 24.0))
                h_cos = float(np.cos(2 * np.pi * hour / 24.0))

                x_cpu = np.array([[h_sin, h_cos, dow, is_wknd, cpu_hist[-1], cpu_hist[-24], float(np.mean(cpu_hist[-6:]))]])
                x_ram = np.array([[h_sin, h_cos, dow, is_wknd, ram_hist[-1], ram_hist[-24], float(np.mean(ram_hist[-6:]))]])

                cpu_tree_preds = [tree.predict(x_cpu)[0] for tree in rf_cpu.estimators_]
                ram_tree_preds = [tree.predict(x_ram)[0] for tree in rf_ram.estimators_]

                pred_cpu = float(np.clip(np.mean(cpu_tree_preds), 0.5, 99.0))
                std_cpu = float(np.std(cpu_tree_preds))
                pred_ram = float(np.clip(np.mean(ram_tree_preds), 2.0, 98.5))
                std_ram = float(np.std(ram_tree_preds))

                cpu_hist.append(pred_cpu)
                ram_hist.append(pred_ram)

                cpu_upper = float(min(99.5, pred_cpu + 1.4 * std_cpu))
                cpu_lower = float(max(0.5, pred_cpu - 1.4 * std_cpu))
                ram_upper = float(min(99.0, pred_ram + 1.4 * std_ram))
                ram_lower = float(max(1.5, pred_ram - 1.4 * std_ram))

                preds.append(
                    {
                        "timestamp": next_ts.isoformat(),
                        "hour_label": next_ts.strftime("%H:%M UTC"),
                        "hour_utc": hour,
                        "predicted_cpu": round(pred_cpu, 2),
                        "cpu_lower": round(cpu_lower, 2),
                        "cpu_upper": round(cpu_upper, 2),
                        "predicted_ram": round(pred_ram, 2),
                        "ram_lower": round(ram_lower, 2),
                        "ram_upper": round(ram_upper, 2),
                    }
                )

                idx = step - 1
                fleet_hourly_accum[idx]["cpu"].append(pred_cpu)
                fleet_hourly_accum[idx]["ram"].append(pred_ram)
                fleet_hourly_accum[idx]["cpu_upper"].append(cpu_upper)
                fleet_hourly_accum[idx]["ram_upper"].append(ram_upper)

            self.server_forecasts[str(server_id)] = preds

        # Aggregate fleet 24h forecast and identify High / Low demand windows
        self.fleet_forecast_24h = []
        for idx in range(horizon):
            ts = forecast_timestamps[idx]
            avg_cpu = float(np.mean(fleet_hourly_accum[idx]["cpu"]))
            avg_ram = float(np.mean(fleet_hourly_accum[idx]["ram"]))
            peak_cpu = float(np.max(fleet_hourly_accum[idx]["cpu"]))
            demand_tier = "high" if (avg_cpu >= 28.0 or peak_cpu >= 72.0) else ("low" if avg_cpu <= 17.5 else "normal")
            self.fleet_forecast_24h.append(
                {
                    "timestamp": ts.isoformat(),
                    "hour_label": ts.strftime("%H:%M"),
                    "hour_utc": ts.hour,
                    "predicted_fleet_cpu": round(avg_cpu, 2),
                    "predicted_fleet_ram": round(avg_ram, 2),
                    "peak_server_cpu": round(peak_cpu, 2),
                    "demand_tier": demand_tier,
                }
            )

        high_hours = [p["hour_label"] for p in self.fleet_forecast_24h if p["demand_tier"] == "high"]
        low_hours = [p["hour_label"] for p in self.fleet_forecast_24h if p["demand_tier"] == "low"]
        peak_point = max(self.fleet_forecast_24h, key=lambda x: x["predicted_fleet_cpu"])
        trough_point = min(self.fleet_forecast_24h, key=lambda x: x["predicted_fleet_cpu"])

        self.demand_periods = {
            "high_demand_hours": high_hours,
            "low_demand_hours": low_hours,
            "peak_window_summary": f"{high_hours[0]} - {high_hours[-1]} UTC" if high_hours else "12:00 - 18:00 UTC",
            "low_window_summary": f"{low_hours[0]} - {low_hours[-1]} UTC" if low_hours else "00:00 - 07:00 UTC",
            "peak_hour": peak_point["hour_label"] + " UTC",
            "peak_fleet_cpu": peak_point["predicted_fleet_cpu"],
            "trough_hour": trough_point["hour_label"] + " UTC",
            "trough_fleet_cpu": trough_point["predicted_fleet_cpu"],
            "recommended_scale_down_hours": len(low_hours),
        }

        self.model_metadata = {
            "utilization_model": "Scikit-learn RandomForestRegressor (36 trees, lag + cyclical hour/dow features)",
            "cost_forecast_model": "Scikit-learn Ridge Regression (trend + weekday seasonality on clean baseline)",
            "anomaly_model": "Scikit-learn IsolationForest + Rolling Z-Score",
            "training_samples_hourly": int(len(self.telemetry_df)),
            "training_samples_daily": int(len(self.billing_df)),
        }

    # ------------------------------------------------------------------
    # 2. Cost Anomaly Detection (IsolationForest + Rolling Z-score)
    # ------------------------------------------------------------------
    def _detect_cost_anomalies(self) -> None:
        df = self.billing_df.copy()
        iso = IsolationForest(contamination=0.10, random_state=42)
        feature_cols = ["total_cost", "ec2_compute", "data_transfer_egress"]
        df["iso_flag"] = iso.fit_predict(df[feature_cols])

        rolling_mean = df["total_cost"].rolling(7, min_periods=3).mean().bfill()
        rolling_std = df["total_cost"].rolling(7, min_periods=3).std().bfill().replace(0, 1.0)
        df["z_score"] = (df["total_cost"] - rolling_mean) / rolling_std
        df["expected_cost"] = rolling_mean.round(2)

        anomalies: list[dict[str, Any]] = []
        for _, row in df.iterrows():
            is_anom = bool(row["iso_flag"] == -1 and row["z_score"] > 1.65) or bool(row["z_score"] >= 2.2)
            if is_anom:
                delta = round(float(row["total_cost"] - row["expected_cost"]), 2)
                pct = round((delta / max(1.0, float(row["expected_cost"]))) * 100.0, 1)
                severity = "critical" if pct >= 30 else "warning"
                cause = row["anomaly_note_seed"] or (
                    "Unexpected spike in Data Transfer & Egress"
                    if row["data_transfer_egress"] > 15
                    else "Elevated compute spend above 7-day rolling baseline"
                )
                anomalies.append(
                    {
                        "date": row["date"],
                        "actual_cost": float(row["total_cost"]),
                        "expected_cost": float(row["expected_cost"]),
                        "excess_spend": delta,
                        "spike_pct": pct,
                        "z_score": round(float(row["z_score"]), 2),
                        "severity": severity,
                        "root_cause": cause,
                        "data_source": "SIMULATED",
                    }
                )

        self.billing_df = df
        self.anomalies = anomalies

    # ------------------------------------------------------------------
    # 3. Per-Server Telemetry Aggregation & Health Classification
    # ------------------------------------------------------------------
    def _summarize_servers(self) -> None:
        summaries: list[dict[str, Any]] = []
        for _, srv in self.servers_df.iterrows():
            sid = str(srv["server_id"])
            t = self.telemetry_df[self.telemetry_df["server_id"] == sid].sort_values("timestamp")
            fc = self.server_forecasts[sid]

            avg_cpu = float(t["cpu_pct"].mean())
            p95_cpu = float(np.percentile(t["cpu_pct"], 95))
            max_cpu = float(t["cpu_pct"].max())
            avg_ram = float(t["ram_pct"].mean())
            p95_ram = float(np.percentile(t["ram_pct"], 95))
            avg_net = float(t["network_mbps"].mean())
            latest_cpu = float(t["cpu_pct"].iloc[-1])
            latest_ram = float(t["ram_pct"].iloc[-1])
            extra_egress_24h = float(t.tail(24)["extra_egress_cost"].sum())

            pred_peak_cpu = max(p["predicted_cpu"] for p in fc)
            pred_avg_cpu = float(np.mean([p["predicted_cpu"] for p in fc]))
            pred_peak_ram = max(p["predicted_ram"] for p in fc)

            idle_ratio = float((t["cpu_pct"] < 5.0).mean() * 100.0)

            if p95_cpu < 8.0 and p95_ram < 15.0:
                status = "idle"
            elif pred_peak_cpu >= 82.0 or p95_cpu >= 82.0 or p95_ram >= 85.0:
                status = "capacity_risk"
            elif p95_cpu < 35.0 and p95_ram < 42.0:
                status = "underutilized"
            else:
                status = "healthy"

            monthly_anomaly_runrate = round(extra_egress_24h * 30.0, 2)

            summaries.append(
                {
                    **srv.to_dict(),
                    "status": status,
                    "current_cpu": round(latest_cpu, 1),
                    "current_ram": round(latest_ram, 1),
                    "avg_cpu": round(avg_cpu, 1),
                    "p95_cpu": round(p95_cpu, 1),
                    "max_cpu": round(max_cpu, 1),
                    "avg_ram": round(avg_ram, 1),
                    "p95_ram": round(p95_ram, 1),
                    "avg_network_mbps": round(avg_net, 1),
                    "idle_time_pct": round(idle_ratio, 1),
                    "predicted_peak_cpu_24h": round(pred_peak_cpu, 1),
                    "predicted_avg_cpu_24h": round(pred_avg_cpu, 1),
                    "predicted_peak_ram_24h": round(pred_peak_ram, 1),
                    "anomaly_extra_monthly_cost": monthly_anomaly_runrate,
                    "effective_monthly_cost": round(float(srv["total_monthly_cost"]) + monthly_anomaly_runrate, 2),
                }
            )
        self.server_summaries = summaries

    # ------------------------------------------------------------------
    # 4. Intelligent Optimization Recommendations & Explanations
    # ------------------------------------------------------------------
    def _pick_rightsize_instance(self, srv: dict[str, Any], upsize: bool = False) -> InstanceSpec:
        current = INSTANCE_CATALOG[srv["instance_type"]]
        peak_cpu_pct = max(srv["p95_cpu"], srv["predicted_peak_cpu_24h"])
        peak_ram_pct = max(srv["p95_ram"], srv["predicted_peak_ram_24h"])

        needed_vcpu_load = current.vcpu * (peak_cpu_pct / 100.0)
        needed_ram_gb = current.ram_gb * (peak_ram_pct / 100.0)

        # Target <= 68% CPU & <= 72% RAM at peak so performance stays protected
        candidates = [
            spec
            for spec in INSTANCE_CATALOG.values()
            if (spec.family == "database") == (current.family == "database")
            and spec.vcpu * 0.68 >= needed_vcpu_load
            and spec.ram_gb * 0.72 >= needed_ram_gb
        ]
        if not candidates:
            return current

        if upsize:
            larger = [c for c in candidates if c.monthly_cost > current.monthly_cost]
            return min(larger, key=lambda s: s.monthly_cost) if larger else max(candidates, key=lambda s: s.vcpu)

        cheaper = [c for c in candidates if c.monthly_cost < current.monthly_cost]
        return min(cheaper, key=lambda s: s.monthly_cost) if cheaper else current

    def _generate_recommendations(self) -> None:
        recs: list[dict[str, Any]] = []
        rec_idx = 1

        for srv in self.server_summaries:
            cur_spec = INSTANCE_CATALOG[srv["instance_type"]]
            sid = srv["server_id"]

            if srv["status"] == "idle":
                if srv["anomaly_extra_monthly_cost"] > 50:
                    # Zombie server with egress spike
                    monthly_save = round(srv["effective_monthly_cost"], 2)
                    recs.append(
                        {
                            "rec_id": f"REC-{rec_idx:03d}",
                            "server_id": sid,
                            "server_name": srv["name"],
                            "environment": srv["environment"],
                            "category": "hibernate_idle",
                            "title": f"Decommission idle {srv['name']} & stop runaway egress",
                            "priority": "critical",
                            "current_config": {
                                "instance_type": cur_spec.instance_type,
                                "vcpu": cur_spec.vcpu,
                                "ram_gb": cur_spec.ram_gb,
                                "monthly_cost": srv["effective_monthly_cost"],
                                "peak_cpu_pct": srv["p95_cpu"],
                                "peak_ram_pct": srv["p95_ram"],
                            },
                            "recommended_config": {
                                "instance_type": "Archived Snapshot Only",
                                "vcpu": 0,
                                "ram_gb": 0,
                                "monthly_cost": 4.50,
                                "projected_peak_cpu_pct": 0.0,
                                "projected_peak_ram_pct": 0.0,
                            },
                            "monthly_savings": round(monthly_save - 4.50, 2),
                            "annual_savings": round((monthly_save - 4.50) * 12, 2),
                            "confidence_pct": 97,
                            "why_explanation": (
                                f"Server averaged just {srv['avg_cpu']}% CPU and {srv['avg_ram']}% RAM over 14 days "
                                f"({srv['idle_time_pct']}% idle time), yet triggered an anomalous cross-region egress surge "
                                f"(~${srv['anomaly_extra_monthly_cost']}/mo run-rate). Archiving disk to cold snapshot eliminates waste."
                            ),
                            "ml_evidence": {
                                "p95_cpu": srv["p95_cpu"],
                                "predicted_peak_cpu_24h": srv["predicted_peak_cpu_24h"],
                                "idle_time_pct": srv["idle_time_pct"],
                                "anomaly_detected": True,
                            },
                            "status": "pending_admin_approval",
                            "requires_admin_approval": True,
                            "approved_by": None,
                            "decision_note": None,
                            "decision_timestamp": None,
                            "data_source": "SIMULATED",
                        }
                    )
                    rec_idx += 1
                else:
                    # Dev / QA idle server -> auto-hibernate / stop outside work or downsize
                    monthly_save = round(cur_spec.monthly_cost * 0.78, 2)
                    target_cost = round(srv["total_monthly_cost"] - monthly_save, 2)
                    recs.append(
                        {
                            "rec_id": f"REC-{rec_idx:03d}",
                            "server_id": sid,
                            "server_name": srv["name"],
                            "environment": srv["environment"],
                            "category": "hibernate_idle",
                            "title": f"Auto-hibernate idle {srv['name']} & downsize to t3.medium",
                            "priority": "high",
                            "current_config": {
                                "instance_type": cur_spec.instance_type,
                                "vcpu": cur_spec.vcpu,
                                "ram_gb": cur_spec.ram_gb,
                                "monthly_cost": srv["total_monthly_cost"],
                                "peak_cpu_pct": srv["p95_cpu"],
                                "peak_ram_pct": srv["p95_ram"],
                            },
                            "recommended_config": {
                                "instance_type": "t3.medium (On-Demand Schedule)",
                                "vcpu": 2,
                                "ram_gb": 4.0,
                                "monthly_cost": target_cost,
                                "projected_peak_cpu_pct": 14.0,
                                "projected_peak_ram_pct": 22.0,
                            },
                            "monthly_savings": monthly_save,
                            "annual_savings": round(monthly_save * 12, 2),
                            "confidence_pct": 95,
                            "why_explanation": (
                                f"ML telemetry shows {srv['name']} stayed idle {srv['idle_time_pct']}% of the last 336 hours "
                                f"(p95 CPU {srv['p95_cpu']}%, predicted 24h peak {srv['predicted_peak_cpu_24h']}%). "
                                "Enabling wake-on-demand hibernation plus moving off oversized r5/c5 hardware preserves data while cutting ~78% cost."
                            ),
                            "ml_evidence": {
                                "p95_cpu": srv["p95_cpu"],
                                "predicted_peak_cpu_24h": srv["predicted_peak_cpu_24h"],
                                "idle_time_pct": srv["idle_time_pct"],
                                "anomaly_detected": False,
                            },
                            "status": "pending_admin_approval",
                            "requires_admin_approval": True,
                            "approved_by": None,
                            "decision_note": None,
                            "decision_timestamp": None,
                            "data_source": "SIMULATED",
                        }
                    )
                    rec_idx += 1

            elif srv["status"] == "underutilized":
                target = self._pick_rightsize_instance(srv, upsize=False)
                if target.instance_type != cur_spec.instance_type:
                    monthly_save = round(cur_spec.monthly_cost - target.monthly_cost, 2)
                    proj_cpu = round(min(72.0, srv["predicted_peak_cpu_24h"] * (cur_spec.vcpu / target.vcpu)), 1)
                    proj_ram = round(min(75.0, srv["predicted_peak_ram_24h"] * (cur_spec.ram_gb / target.ram_gb)), 1)
                    recs.append(
                        {
                            "rec_id": f"REC-{rec_idx:03d}",
                            "server_id": sid,
                            "server_name": srv["name"],
                            "environment": srv["environment"],
                            "category": "rightsize_down",
                            "title": f"Rightsize {srv['name']} ({cur_spec.instance_type} -> {target.instance_type})",
                            "priority": "high" if monthly_save >= 100 else "medium",
                            "current_config": {
                                "instance_type": cur_spec.instance_type,
                                "vcpu": cur_spec.vcpu,
                                "ram_gb": cur_spec.ram_gb,
                                "monthly_cost": srv["total_monthly_cost"],
                                "peak_cpu_pct": srv["p95_cpu"],
                                "peak_ram_pct": srv["p95_ram"],
                            },
                            "recommended_config": {
                                "instance_type": target.instance_type,
                                "vcpu": target.vcpu,
                                "ram_gb": target.ram_gb,
                                "monthly_cost": round(target.monthly_cost + srv["storage_monthly_cost"], 2),
                                "projected_peak_cpu_pct": proj_cpu,
                                "projected_peak_ram_pct": proj_ram,
                            },
                            "monthly_savings": monthly_save,
                            "annual_savings": round(monthly_save * 12, 2),
                            "confidence_pct": 92,
                            "why_explanation": (
                                f"14-day p95 CPU is only {srv['p95_cpu']}% and ML forecasts a 24h peak of {srv['predicted_peak_cpu_24h']}%. "
                                f"Moving from {cur_spec.instance_type} ({cur_spec.vcpu} vCPU, {cur_spec.ram_gb} GB) to "
                                f"{target.instance_type} ({target.vcpu} vCPU, {target.ram_gb} GB) keeps peak utilization around {proj_cpu}% CPU with safe SLA headroom."
                            ),
                            "ml_evidence": {
                                "p95_cpu": srv["p95_cpu"],
                                "predicted_peak_cpu_24h": srv["predicted_peak_cpu_24h"],
                                "idle_time_pct": srv["idle_time_pct"],
                                "anomaly_detected": False,
                            },
                            "status": "pending_admin_approval",
                            "requires_admin_approval": True,
                            "approved_by": None,
                            "decision_note": None,
                            "decision_timestamp": None,
                            "data_source": "SIMULATED",
                        }
                    )
                    rec_idx += 1

            elif srv["workload_pattern"] == "diurnal_heavy_night_low":
                # Recommend both rightsizing & scheduled night/weekend scaling
                target = INSTANCE_CATALOG["r5.xlarge"]
                schedule_save = round(target.monthly_cost * 0.35, 2)
                rightsize_save = round(cur_spec.monthly_cost - target.monthly_cost, 2)
                total_save = round(rightsize_save + schedule_save, 2)
                recs.append(
                    {
                        "rec_id": f"REC-{rec_idx:03d}",
                        "server_id": sid,
                        "server_name": srv["name"],
                        "environment": srv["environment"],
                        "category": "schedule_scaling",
                        "title": f"Rightsize & schedule off-peak scaling for {srv['name']}",
                        "priority": "high",
                        "current_config": {
                            "instance_type": cur_spec.instance_type,
                            "vcpu": cur_spec.vcpu,
                            "ram_gb": cur_spec.ram_gb,
                            "monthly_cost": srv["total_monthly_cost"],
                            "peak_cpu_pct": srv["p95_cpu"],
                            "peak_ram_pct": srv["p95_ram"],
                        },
                        "recommended_config": {
                            "instance_type": f"{target.instance_type} (Auto-Pause Night)",
                            "vcpu": target.vcpu,
                            "ram_gb": target.ram_gb,
                            "monthly_cost": round(srv["total_monthly_cost"] - total_save, 2),
                            "projected_peak_cpu_pct": 66.5,
                            "projected_peak_ram_pct": 68.0,
                        },
                        "monthly_savings": total_save,
                        "annual_savings": round(total_save * 12, 2),
                        "confidence_pct": 90,
                        "why_explanation": (
                            f"ML demand analysis identified strong daytime peaks ({self.demand_periods['peak_window_summary']}) "
                            f"and low overnight utilization ({self.demand_periods['low_window_summary']}). "
                            f"Downsizing {cur_spec.instance_type} -> {target.instance_type} plus pausing batch workers during low-demand nights saves ${total_save}/mo."
                        ),
                        "ml_evidence": {
                            "p95_cpu": srv["p95_cpu"],
                            "predicted_peak_cpu_24h": srv["predicted_peak_cpu_24h"],
                            "low_demand_hours": self.demand_periods["recommended_scale_down_hours"],
                            "anomaly_detected": False,
                        },
                        "status": "pending_admin_approval",
                        "requires_admin_approval": True,
                        "approved_by": None,
                        "decision_note": None,
                        "decision_timestamp": None,
                        "data_source": "SIMULATED",
                    }
                )
                rec_idx += 1

            elif srv["status"] == "capacity_risk":
                target = self._pick_rightsize_instance(srv, upsize=True)
                cost_delta = round(cur_spec.monthly_cost - target.monthly_cost, 2)  # negative = cost increase
                proj_cpu = round(srv["predicted_peak_cpu_24h"] * (cur_spec.vcpu / target.vcpu), 1)
                proj_ram = round(srv["predicted_peak_ram_24h"] * (cur_spec.ram_gb / target.ram_gb), 1)
                recs.append(
                    {
                        "rec_id": f"REC-{rec_idx:03d}",
                        "server_id": sid,
                        "server_name": srv["name"],
                        "environment": srv["environment"],
                        "category": "rightsize_up",
                        "title": f"Scale up {srv['name']} to prevent predicted capacity shortage",
                        "priority": "critical",
                        "current_config": {
                            "instance_type": cur_spec.instance_type,
                            "vcpu": cur_spec.vcpu,
                            "ram_gb": cur_spec.ram_gb,
                            "monthly_cost": srv["total_monthly_cost"],
                            "peak_cpu_pct": srv["p95_cpu"],
                            "peak_ram_pct": srv["p95_ram"],
                        },
                        "recommended_config": {
                            "instance_type": target.instance_type,
                            "vcpu": target.vcpu,
                            "ram_gb": target.ram_gb,
                            "monthly_cost": round(target.monthly_cost + srv["storage_monthly_cost"], 2),
                            "projected_peak_cpu_pct": proj_cpu,
                            "projected_peak_ram_pct": proj_ram,
                        },
                        "monthly_savings": cost_delta,
                        "annual_savings": round(cost_delta * 12, 2),
                        "confidence_pct": 94,
                        "why_explanation": (
                            f"Capacity Alert: RandomForest ML forecasts {srv['name']} hitting {srv['predicted_peak_cpu_24h']}% CPU "
                            f"and {srv['predicted_peak_ram_24h']}% RAM within 24h (p95 already {srv['p95_cpu']}%). "
                            f"Scaling to {target.instance_type} (+${abs(cost_delta):.2f}/mo) lowers peak CPU to ~{proj_cpu}% and protects login SLA."
                        ),
                        "ml_evidence": {
                            "p95_cpu": srv["p95_cpu"],
                            "predicted_peak_cpu_24h": srv["predicted_peak_cpu_24h"],
                            "capacity_shortage_risk": True,
                        },
                        "status": "pending_admin_approval",
                        "requires_admin_approval": True,
                        "approved_by": None,
                        "decision_note": None,
                        "decision_timestamp": None,
                        "data_source": "SIMULATED",
                    }
                )
                rec_idx += 1

        # Sort highest savings first (keeping critical capacity warnings clearly visible)
        recs.sort(key=lambda r: (r["priority"] != "critical", -r["monthly_savings"]))
        for idx, rec in enumerate(recs, start=1):
            rec["rec_id"] = f"REC-{idx:03d}"
        self.recommendations = recs

    # ------------------------------------------------------------------
    # 5. 30-Day ML Cloud Spend Forecast (Baseline vs. Optimized)
    # ------------------------------------------------------------------
    def _forecast_costs_30d(self) -> None:
        df = self.billing_df.copy()
        df["date_dt"] = pd.to_datetime(df["date"])
        df["dow"] = df["date_dt"].dt.dayofweek
        df["is_weekend"] = (df["dow"] >= 5).astype(int)

        anomaly_dates = {a["date"] for a in self.anomalies}
        clean = df[~df["date"].isin(anomaly_dates)]
        if len(clean) < 10:
            clean = df

        model = Ridge(alpha=1.5)
        x_train = clean[["day_index", "is_weekend"]].to_numpy()
        y_train = clean["total_cost"].to_numpy()
        model.fit(x_train, y_train)

        residual_std = float(np.std(y_train - model.predict(x_train)))
        last_day_idx = int(df["day_index"].iloc[-1])
        last_date = df["date_dt"].iloc[-1].date()

        # Calculate current approved & pending net monthly savings
        pending_net_monthly = sum(r["monthly_savings"] for r in self.recommendations if r["status"] == "pending_admin_approval")
        approved_net_monthly = sum(r["monthly_savings"] for r in self.recommendations if r["status"] == "approved")
        total_potential_daily_save = (pending_net_monthly + approved_net_monthly) / 30.0
        approved_daily_save = approved_net_monthly / 30.0

        forecast: list[dict[str, Any]] = []
        for step in range(1, 31):
            future_date = last_date + timedelta(days=step)
            d_idx = last_day_idx + step
            is_wknd = 1 if future_date.weekday() >= 5 else 0
            raw_pred = float(model.predict(np.array([[d_idx, is_wknd]]))[0])
            # Reflect already-approved optimizations in baseline forecast
            baseline_pred = max(15.0, raw_pred - approved_daily_save)
            optimized_pred = max(12.0, raw_pred - total_potential_daily_save)
            band = 1.65 * residual_std * (1.0 + step * 0.015)

            forecast.append(
                {
                    "date": future_date.isoformat(),
                    "baseline_forecast": round(baseline_pred, 2),
                    "optimized_forecast": round(optimized_pred, 2),
                    "lower_band": round(max(10.0, baseline_pred - band), 2),
                    "upper_band": round(baseline_pred + band, 2),
                    "data_source": "SIMULATED_ML_FORECAST",
                }
            )
        self.cost_forecast_30d = forecast

    # ------------------------------------------------------------------
    # 6. Smart Alerts Center
    # ------------------------------------------------------------------
    def _generate_smart_alerts(self) -> None:
        alerts: list[dict[str, Any]] = []
        alert_id = 1

        # Capacity shortage alerts
        for srv in self.server_summaries:
            if srv["status"] == "capacity_risk":
                alerts.append(
                    {
                        "alert_id": f"ALT-{alert_id:03d}",
                        "category": "capacity_shortage",
                        "severity": "critical",
                        "title": f"Predicted Capacity Shortage on {srv['name']}",
                        "resource": srv["name"],
                        "metric": f"24h ML Peak CPU {srv['predicted_peak_cpu_24h']}% / RAM {srv['predicted_peak_ram_24h']}%",
                        "message": (
                            f"Traffic growth pushes {srv['name']} ({srv['instance_type']}) above 82% utilization during peak hours. "
                            "Admin approval recommended to scale up."
                        ),
                        "recommended_action": "Scale up to m5.xlarge",
                        "data_source": "SIMULATED",
                    }
                )
                alert_id += 1

        # Cost anomaly alerts
        for anom in self.anomalies:
            alerts.append(
                {
                    "alert_id": f"ALT-{alert_id:03d}",
                    "category": "unusual_usage",
                    "severity": anom["severity"],
                    "title": f"Unusual Spend Spike (+{anom['spike_pct']}%) on {anom['date']}",
                    "resource": "Data Transfer & Egress / Fleet",
                    "metric": f"${anom['actual_cost']} vs expected ${anom['expected_cost']}",
                    "message": anom["root_cause"],
                    "recommended_action": "Inspect legacy-batch-exporter & approve decommission",
                    "data_source": "SIMULATED",
                }
            )
            alert_id += 1

        # Idle resource alerts
        idle_servers = [s for s in self.server_summaries if s["status"] == "idle"]
        for srv in idle_servers:
            alerts.append(
                {
                    "alert_id": f"ALT-{alert_id:03d}",
                    "category": "idle_resource",
                    "severity": "warning",
                    "title": f"Idle Cloud Resource: {srv['name']} ({srv['idle_time_pct']}% idle)",
                    "resource": srv["name"],
                    "metric": f"Avg CPU {srv['avg_cpu']}% | Cost ${srv['effective_monthly_cost']}/mo",
                    "message": (
                        f"{srv['name']} ({srv['instance_type']}) is running 24/7 in {srv['environment']} with minimal activity."
                    ),
                    "recommended_action": "Approve hibernation or archive snapshot",
                    "data_source": "SIMULATED",
                }
            )
            alert_id += 1

        self.alerts = alerts

    # ------------------------------------------------------------------
    # Public Query & Mutation Methods
    # ------------------------------------------------------------------
    def get_savings_summary(self) -> dict[str, Any]:
        current_monthly_spend = round(sum(s["effective_monthly_cost"] for s in self.server_summaries), 2)
        pending_monthly = round(
            sum(r["monthly_savings"] for r in self.recommendations if r["status"] == "pending_admin_approval"), 2
        )
        approved_monthly = round(
            sum(r["monthly_savings"] for r in self.recommendations if r["status"] == "approved"), 2
        )
        total_net_monthly = round(pending_monthly + approved_monthly, 2)
        gross_positive_monthly = round(
            sum(r["monthly_savings"] for r in self.recommendations if r["monthly_savings"] > 0 and r["status"] != "rejected"),
            2,
        )
        projected_optimized_monthly = round(max(0.0, current_monthly_spend - pending_monthly), 2)
        savings_pct = round((total_net_monthly / max(1.0, current_monthly_spend + approved_monthly)) * 100.0, 1)

        return {
            "current_monthly_spend": current_monthly_spend,
            "current_annual_runrate": round(current_monthly_spend * 12, 2),
            "pending_monthly_savings": pending_monthly,
            "pending_annual_savings": round(pending_monthly * 12, 2),
            "approved_monthly_savings": approved_monthly,
            "approved_annual_savings": round(approved_monthly * 12, 2),
            "total_estimated_monthly_savings": total_net_monthly,
            "total_estimated_annual_savings": round(total_net_monthly * 12, 2),
            "gross_waste_monthly": gross_positive_monthly,
            "projected_optimized_monthly_spend": projected_optimized_monthly,
            "optimization_potential_pct": savings_pct,
        }

    def get_overview(self) -> dict[str, Any]:
        savings = self.get_savings_summary()
        total_servers = len(self.server_summaries)
        idle_count = sum(1 for s in self.server_summaries if s["status"] == "idle")
        underutilized_count = sum(1 for s in self.server_summaries if s["status"] == "underutilized")
        capacity_risk_count = sum(1 for s in self.server_summaries if s["status"] == "capacity_risk")
        healthy_count = sum(1 for s in self.server_summaries if s["status"] == "healthy")

        avg_fleet_cpu = round(float(np.mean([s["avg_cpu"] for s in self.server_summaries])), 1)
        avg_fleet_ram = round(float(np.mean([s["avg_ram"] for s in self.server_summaries])), 1)

        # Breakdown by environment
        env_map: dict[str, float] = {}
        svc_map: dict[str, float] = {}
        for s in self.server_summaries:
            env_map[s["environment"]] = round(env_map.get(s["environment"], 0.0) + s["effective_monthly_cost"], 2)
            svc_map[s["service"]] = round(svc_map.get(s["service"], 0.0) + s["effective_monthly_cost"], 2)

        cost_by_environment = [
            {"name": k, "monthly_cost": v, "share_pct": round(v / max(1.0, savings["current_monthly_spend"]) * 100, 1)}
            for k, v in sorted(env_map.items(), key=lambda item: -item[1])
        ]
        cost_by_service = [
            {"name": k, "monthly_cost": v, "share_pct": round(v / max(1.0, savings["current_monthly_spend"]) * 100, 1)}
            for k, v in sorted(svc_map.items(), key=lambda item: -item[1])
        ]

        # 30-day billing totals
        mtd_spend_30d = round(float(self.billing_df["total_cost"].sum()), 2)
        forecast_next_30d_baseline = round(sum(p["baseline_forecast"] for p in self.cost_forecast_30d), 2)
        forecast_next_30d_optimized = round(sum(p["optimized_forecast"] for p in self.cost_forecast_30d), 2)

        return {
            "app_name": "Smart Cloud Cost Guardian",
            "data_mode": {
                "is_simulated": True,
                "label": "Simulated Cloud Telemetry Active",
                "description": "Running on deterministic 14-day hourly metrics & 30-day billing simulation. No paid AWS resources connected.",
                "future_integrations": ["AWS CloudWatch", "AWS Cost Explorer", "AWS Compute Optimizer"],
            },
            "kpis": {
                "estimated_monthly_spend": savings["current_monthly_spend"],
                "last_30d_billed_spend": mtd_spend_30d,
                "forecast_next_30d_baseline": forecast_next_30d_baseline,
                "forecast_next_30d_optimized": forecast_next_30d_optimized,
                "avg_fleet_cpu_pct": avg_fleet_cpu,
                "avg_fleet_ram_pct": avg_fleet_ram,
                "total_servers": total_servers,
                "active_healthy_servers": healthy_count,
                "underutilized_servers": underutilized_count,
                "idle_servers": idle_count,
                "capacity_risk_servers": capacity_risk_count,
                "pending_recommendations": sum(
                    1 for r in self.recommendations if r["status"] == "pending_admin_approval"
                ),
                "active_alerts": len(self.alerts),
            },
            "savings": savings,
            "cost_by_environment": cost_by_environment,
            "cost_by_service": cost_by_service,
            "demand_periods": self.demand_periods,
            "model_metadata": self.model_metadata,
        }

    def get_server_metrics(self, server_id: str | None = None, hours: int = 72) -> dict[str, Any]:
        hours = max(12, min(336, hours))
        if server_id and server_id != "fleet":
            sub = self.telemetry_df[self.telemetry_df["server_id"] == server_id].sort_values("timestamp").tail(hours)
            if sub.empty:
                raise KeyError(f"Unknown server_id: {server_id}")
            history = [
                {
                    "timestamp": row["timestamp"].isoformat(),
                    "label": row["timestamp"].strftime("%m/%d %H:%M"),
                    "cpu_pct": float(row["cpu_pct"]),
                    "ram_pct": float(row["ram_pct"]),
                    "network_mbps": float(row["network_mbps"]),
                    "hourly_cost": float(row["hourly_cost"]),
                }
                for _, row in sub.iterrows()
            ]
            forecast = self.server_forecasts[server_id]
            server_info = next(s for s in self.server_summaries if s["server_id"] == server_id)
            return {
                "scope": server_id,
                "server": server_info,
                "history": history,
                "forecast_24h": forecast,
                "data_source": "SIMULATED",
            }

        # Fleet-wide hourly average
        grouped = (
            self.telemetry_df.groupby("timestamp", as_index=False)
            .agg(
                cpu_pct=("cpu_pct", "mean"),
                ram_pct=("ram_pct", "mean"),
                network_mbps=("network_mbps", "sum"),
                hourly_cost=("hourly_cost", "sum"),
            )
            .sort_values("timestamp")
            .tail(hours)
        )
        history = [
            {
                "timestamp": row["timestamp"].isoformat(),
                "label": row["timestamp"].strftime("%m/%d %H:%M"),
                "cpu_pct": round(float(row["cpu_pct"]), 2),
                "ram_pct": round(float(row["ram_pct"]), 2),
                "network_mbps": round(float(row["network_mbps"]), 1),
                "hourly_cost": round(float(row["hourly_cost"]), 2),
            }
            for _, row in grouped.iterrows()
        ]
        return {
            "scope": "fleet",
            "server": None,
            "history": history,
            "forecast_24h": self.fleet_forecast_24h,
            "data_source": "SIMULATED",
        }

    def get_cost_analysis(self) -> dict[str, Any]:
        daily_history = [
            {
                "date": row["date"],
                "ec2_compute": float(row["ec2_compute"]),
                "eks_kubernetes": float(row["eks_kubernetes"]),
                "rds_database": float(row["rds_database"]),
                "ebs_storage": float(row["ebs_storage"]),
                "data_transfer_egress": float(row["data_transfer_egress"]),
                "total_cost": float(row["total_cost"]),
                "expected_cost": float(row["expected_cost"]),
                "is_anomaly": any(a["date"] == row["date"] for a in self.anomalies),
            }
            for _, row in self.billing_df.iterrows()
        ]
        return {
            "daily_history_30d": daily_history,
            "forecast_30d": self.cost_forecast_30d,
            "anomalies": self.anomalies,
            "savings": self.get_savings_summary(),
            "data_source": "SIMULATED",
        }

    def apply_admin_decision(
        self,
        rec_id: str,
        decision: str,
        admin_name: str,
        comment: str = "",
        confirm_guard: bool = False,
    ) -> dict[str, Any]:
        if decision not in ("approve", "reject", "reset"):
            raise ValueError("Decision must be 'approve', 'reject', or 'reset'.")
        if not admin_name.strip():
            raise ValueError("Administrator name is required for audit compliance.")
        if decision == "approve" and not confirm_guard:
            raise ValueError("Administrator approval checkbox confirmation is required before applying changes.")

        rec = next((r for r in self.recommendations if r["rec_id"] == rec_id), None)
        if rec is None:
            raise KeyError(f"Recommendation {rec_id} not found.")

        now_iso = datetime.now(timezone.utc).isoformat()
        if decision == "approve":
            rec["status"] = "approved"
            # Update simulated server summary to reflect the approved change in simulation
            for srv in self.server_summaries:
                if srv["server_id"] == rec["server_id"]:
                    new_cost = rec["recommended_config"]["monthly_cost"]
                    srv["effective_monthly_cost"] = new_cost
                    srv["total_monthly_cost"] = new_cost
                    srv["instance_type"] = rec["recommended_config"]["instance_type"]
                    srv["vcpu"] = rec["recommended_config"]["vcpu"]
                    srv["ram_gb"] = rec["recommended_config"]["ram_gb"]
                    srv["status"] = "healthy" if rec["category"] != "hibernate_idle" else "hibernated"
                    srv["anomaly_extra_monthly_cost"] = 0.0
        elif decision == "reject":
            rec["status"] = "rejected"
        else:
            rec["status"] = "pending_admin_approval"

        rec["approved_by"] = admin_name.strip()
        rec["decision_note"] = comment.strip() or f"Admin {decision} executed in sandbox simulation"
        rec["decision_timestamp"] = now_iso

        # Recompute 30-day optimized vs baseline forecast
        self._forecast_costs_30d()

        audit_entry = {
            "audit_id": f"AUD-{len(self.audit_log) + 1:04d}",
            "timestamp": now_iso,
            "rec_id": rec_id,
            "server_name": rec["server_name"],
            "action": decision.upper(),
            "admin_name": admin_name.strip(),
            "comment": rec["decision_note"],
            "monthly_impact": rec["monthly_savings"],
            "execution_target": "SIMULATION_SANDBOX_ONLY (Real AWS execution locked)",
        }
        self.audit_log.insert(0, audit_entry)
        return {
            "recommendation": rec,
            "audit_entry": audit_entry,
            "savings": self.get_savings_summary(),
        }

    def simulate_what_if(
        self,
        workload_level: str = "normal",
        traffic_multiplier: float | None = None,
        auto_scaling_enabled: bool = True,
        apply_rightsizing: bool = True,
    ) -> dict[str, Any]:
        preset_multipliers = {"low": 0.55, "normal": 1.0, "high": 1.70}
        level = workload_level.lower()
        if level not in preset_multipliers:
            raise ValueError("workload_level must be 'low', 'normal', or 'high'.")

        mult = float(traffic_multiplier) if traffic_multiplier is not None else preset_multipliers[level]
        mult = max(0.2, min(4.0, mult))

        current_total_cost = 0.0
        simulated_total_cost = 0.0
        server_plans: list[dict[str, Any]] = []
        sla_warnings: list[str] = []

        for srv in self.server_summaries:
            cur_spec = INSTANCE_CATALOG.get(srv["instance_type"]) or INSTANCE_CATALOG["m5.large"]
            base_cost = srv["effective_monthly_cost"]
            current_total_cost += base_cost

            # Scale predicted CPU and RAM by workload multiplier
            sim_peak_cpu = round(min(180.0, srv["predicted_peak_cpu_24h"] * mult), 1)
            sim_peak_ram = round(min(160.0, srv["predicted_peak_ram_24h"] * (0.45 + 0.55 * mult)), 1)

            # Determine required vCPU and RAM to stay safely under 75% utilization
            req_vcpu = max(1.0, (cur_spec.vcpu * (sim_peak_cpu / 100.0)) / 0.72)
            req_ram = max(1.0, (cur_spec.ram_gb * (sim_peak_ram / 100.0)) / 0.75)

            if srv["status"] == "idle" and apply_rightsizing and level != "high":
                rec_spec_name = "Hibernated / Archived"
                nodes_needed = 0
                sim_cost = 4.50
                projected_cpu = 0.0
                status_note = "Idle server parked with snapshot only"
            else:
                # Choose suitable instance from catalog
                same_db = cur_spec.family == "database"
                eligible = [
                    spec
                    for spec in INSTANCE_CATALOG.values()
                    if (spec.family == "database") == same_db
                ]
                # Try single instance first, otherwise scale horizontally
                single_fit = [s for s in eligible if s.vcpu >= req_vcpu and s.ram_gb >= req_ram]
                if single_fit and (apply_rightsizing or level == "high"):
                    chosen = min(single_fit, key=lambda s: s.monthly_cost)
                    nodes_needed = 1
                elif not apply_rightsizing and sim_peak_cpu <= 82.0 and sim_peak_ram <= 85.0:
                    chosen = cur_spec
                    nodes_needed = 1
                else:
                    chosen = max(eligible, key=lambda s: s.vcpu)
                    nodes_needed = max(1, int(np.ceil(max(req_vcpu / chosen.vcpu, req_ram / chosen.ram_gb))))

                if not apply_rightsizing and level == "normal":
                    chosen = cur_spec
                    nodes_needed = 1

                rec_spec_name = f"{chosen.instance_type}" + (f" x{nodes_needed}" if nodes_needed > 1 else "")
                # Auto-scaling reduces off-peak compute hours by ~28% for diurnal/batch servers
                scale_discount = 0.72 if (auto_scaling_enabled and srv["environment"] != "Production") else (
                    0.86 if (auto_scaling_enabled and srv["workload_pattern"] == "diurnal_heavy_night_low") else 1.0
                )
                sim_cost = round((chosen.monthly_cost * nodes_needed * scale_discount) + srv["storage_monthly_cost"], 2)
                projected_cpu = round(min(99.0, (cur_spec.vcpu * sim_peak_cpu) / (chosen.vcpu * nodes_needed)), 1)

                if projected_cpu > 85.0:
                    sla_warnings.append(f"{srv['name']} reaches {projected_cpu}% CPU under {level} load.")
                    status_note = "High utilization warning"
                elif nodes_needed > 1:
                    status_note = f"Auto-scaled to {nodes_needed} nodes for SLA safety"
                elif chosen.monthly_cost < cur_spec.monthly_cost:
                    status_note = "Rightsized smaller instance"
                elif chosen.monthly_cost > cur_spec.monthly_cost:
                    status_note = "Scaled up for workload demand"
                else:
                    status_note = "Optimal current capacity"

            simulated_total_cost += sim_cost
            server_plans.append(
                {
                    "server_id": srv["server_id"],
                    "server_name": srv["name"],
                    "environment": srv["environment"],
                    "current_instance": srv["instance_type"],
                    "simulated_instance": rec_spec_name,
                    "nodes_needed": nodes_needed,
                    "simulated_peak_cpu_pct": projected_cpu if nodes_needed > 0 else 0.0,
                    "current_monthly_cost": round(base_cost, 2),
                    "simulated_monthly_cost": sim_cost,
                    "monthly_delta": round(sim_cost - base_cost, 2),
                    "note": status_note,
                }
            )

        current_total_cost = round(current_total_cost, 2)
        simulated_total_cost = round(simulated_total_cost, 2)
        monthly_diff = round(simulated_total_cost - current_total_cost, 2)

        # Also return side-by-side comparison across Low, Normal, High presets for quick visual comparison
        preset_comparison = []
        for preset_name, preset_mult in preset_multipliers.items():
            # Quick analytical estimate using same rules
            est_cost = 0.0
            est_vcpu = 0
            for srv in self.server_summaries:
                cur_spec = INSTANCE_CATALOG.get(srv["instance_type"]) or INSTANCE_CATALOG["m5.large"]
                if srv["status"] == "idle" and apply_rightsizing and preset_name != "high":
                    est_cost += 4.50
                    continue
                p_cpu = srv["predicted_peak_cpu_24h"] * preset_mult
                r_vcpu = max(1.0, (cur_spec.vcpu * (p_cpu / 100.0)) / 0.72)
                same_db = cur_spec.family == "database"
                eligible = [s for s in INSTANCE_CATALOG.values() if (s.family == "database") == same_db]
                fit = [s for s in eligible if s.vcpu >= r_vcpu]
                chosen = min(fit, key=lambda s: s.monthly_cost) if fit else max(eligible, key=lambda s: s.vcpu)
                nodes = 1 if fit else max(1, int(np.ceil(r_vcpu / chosen.vcpu)))
                disc = 0.78 if auto_scaling_enabled and srv["environment"] != "Production" else 1.0
                est_cost += (chosen.monthly_cost * nodes * disc) + srv["storage_monthly_cost"]
                est_vcpu += chosen.vcpu * nodes
            preset_comparison.append(
                {
                    "scenario": preset_name.capitalize(),
                    "traffic_multiplier": preset_mult,
                    "total_vcpu_required": est_vcpu,
                    "monthly_cost": round(est_cost, 2),
                    "annual_cost": round(est_cost * 12, 2),
                }
            )

        return {
            "inputs": {
                "workload_level": level,
                "traffic_multiplier": round(mult, 2),
                "auto_scaling_enabled": auto_scaling_enabled,
                "apply_rightsizing": apply_rightsizing,
            },
            "summary": {
                "current_monthly_cost": current_total_cost,
                "simulated_monthly_cost": simulated_total_cost,
                "monthly_difference": monthly_diff,
                "annual_difference": round(monthly_diff * 12, 2),
                "total_nodes_required": sum(p["nodes_needed"] for p in server_plans),
                "sla_status": "At Risk" if sla_warnings else "Protected (<75% target peak)",
                "sla_warnings": sla_warnings,
            },
            "preset_comparison": preset_comparison,
            "server_plans": server_plans,
            "data_source": "SIMULATED_WHAT_IF",
        }
