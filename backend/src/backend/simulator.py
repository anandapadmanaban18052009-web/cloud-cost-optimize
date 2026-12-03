"""Simulated Cloud Telemetry & Billing Data Generator.

Clearly tagged as SIMULATED data for safe local execution without paid AWS accounts.
Designed behind a clean CloudDataProvider shape so future AWS CloudWatch & Cost Explorer
adapters can plug in seamlessly.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
import pandas as pd

from .catalog import INSTANCE_CATALOG


@dataclass
class SimulatedServerProfile:
    server_id: str
    name: str
    environment: str
    service: str
    region: str
    instance_type: str
    workload_pattern: str  # diurnal_prod, steady_db, spiky_high, underutilized, idle, zombie_spike
    base_cpu: float
    peak_cpu_boost: float
    base_ram: float
    peak_ram_boost: float
    base_net_mbps: float
    storage_gb: int
    owner_team: str
    uptime_hours_per_day: float = 24.0

    def to_metadata(self) -> dict[str, Any]:
        spec = INSTANCE_CATALOG[self.instance_type]
        storage_monthly = round(self.storage_gb * 0.08, 2)
        compute_monthly = spec.monthly_cost
        data = asdict(self)
        data.update(
            {
                "vcpu": spec.vcpu,
                "ram_gb": spec.ram_gb,
                "family": spec.family,
                "hourly_cost": spec.hourly_cost,
                "compute_monthly_cost": compute_monthly,
                "storage_monthly_cost": storage_monthly,
                "total_monthly_cost": round(compute_monthly + storage_monthly, 2),
                "data_source": "SIMULATED",
                "is_simulated": True,
            }
        )
        return data


SERVER_PROFILES: list[SimulatedServerProfile] = [
    SimulatedServerProfile(
        server_id="srv-prod-gw-01",
        name="prod-api-gateway-01",
        environment="Production",
        service="EC2 Compute",
        region="us-east-1",
        instance_type="c5.2xlarge",
        workload_pattern="diurnal_prod",
        base_cpu=32.0,
        peak_cpu_boost=42.0,
        base_ram=44.0,
        peak_ram_boost=24.0,
        base_net_mbps=480.0,
        storage_gb=120,
        owner_team="Platform Core",
    ),
    SimulatedServerProfile(
        server_id="srv-prod-chk-02",
        name="prod-checkout-svc",
        environment="Production",
        service="EC2 Compute",
        region="us-east-1",
        instance_type="m5.xlarge",
        workload_pattern="underutilized",
        base_cpu=12.0,
        peak_cpu_boost=14.0,
        base_ram=19.0,
        peak_ram_boost=11.0,
        base_net_mbps=140.0,
        storage_gb=80,
        owner_team="Checkout Squad",
    ),
    SimulatedServerProfile(
        server_id="srv-data-ana-03",
        name="prod-analytics-worker",
        environment="Data & ML",
        service="EC2 Compute",
        region="us-west-2",
        instance_type="r5.2xlarge",
        workload_pattern="diurnal_heavy_night_low",
        base_cpu=11.0,
        peak_cpu_boost=34.0,
        base_ram=24.0,
        peak_ram_boost=26.0,
        base_net_mbps=310.0,
        storage_gb=500,
        owner_team="Data Engineering",
    ),
    SimulatedServerProfile(
        server_id="srv-prod-auth-04",
        name="prod-auth-cluster",
        environment="Production",
        service="EC2 Compute",
        region="us-east-1",
        instance_type="m5.large",
        workload_pattern="spiky_high",
        base_cpu=64.0,
        peak_cpu_boost=28.0,
        base_ram=71.0,
        peak_ram_boost=20.0,
        base_net_mbps=620.0,
        storage_gb=100,
        owner_team="Identity & Security",
    ),
    SimulatedServerProfile(
        server_id="srv-stg-app-05",
        name="staging-app-server",
        environment="Staging",
        service="EC2 Compute",
        region="us-east-1",
        instance_type="m5.xlarge",
        workload_pattern="underutilized",
        base_cpu=6.5,
        peak_cpu_boost=10.5,
        base_ram=14.0,
        peak_ram_boost=9.0,
        base_net_mbps=45.0,
        storage_gb=100,
        owner_team="Release Engineering",
    ),
    SimulatedServerProfile(
        server_id="srv-dev-ml-06",
        name="dev-sandbox-ml",
        environment="Dev & QA",
        service="EC2 Compute",
        region="us-west-2",
        instance_type="r5.xlarge",
        workload_pattern="idle",
        base_cpu=2.1,
        peak_cpu_boost=2.4,
        base_ram=6.5,
        peak_ram_boost=2.0,
        base_net_mbps=8.0,
        storage_gb=250,
        owner_team="Applied AI Lab",
    ),
    SimulatedServerProfile(
        server_id="srv-qa-run-07",
        name="qa-integration-runner",
        environment="Dev & QA",
        service="EC2 Compute",
        region="us-east-1",
        instance_type="c5.xlarge",
        workload_pattern="idle",
        base_cpu=3.0,
        peak_cpu_boost=4.5,
        base_ram=7.5,
        peak_ram_boost=3.5,
        base_net_mbps=14.0,
        storage_gb=80,
        owner_team="QA Automation",
    ),
    SimulatedServerProfile(
        server_id="srv-prod-db-08",
        name="prod-postgres-primary",
        environment="Production",
        service="RDS Database",
        region="us-east-1",
        instance_type="db.r5.large",
        workload_pattern="steady_db",
        base_cpu=42.0,
        peak_cpu_boost=20.0,
        base_ram=58.0,
        peak_ram_boost=13.0,
        base_net_mbps=290.0,
        storage_gb=400,
        owner_team="Platform Core",
    ),
    SimulatedServerProfile(
        server_id="srv-k8s-node-09",
        name="k8s-worker-node-04",
        environment="Production",
        service="EKS / Kubernetes",
        region="us-east-1",
        instance_type="m5.2xlarge",
        workload_pattern="underutilized",
        base_cpu=14.0,
        peak_cpu_boost=13.0,
        base_ram=21.0,
        peak_ram_boost=12.0,
        base_net_mbps=195.0,
        storage_gb=160,
        owner_team="Cloud Infra",
    ),
    SimulatedServerProfile(
        server_id="srv-leg-exp-10",
        name="legacy-batch-exporter",
        environment="Dev & QA",
        service="Data Transfer & Egress",
        region="eu-west-1",
        instance_type="m5.large",
        workload_pattern="zombie_spike",
        base_cpu=1.4,
        peak_cpu_boost=1.8,
        base_ram=4.5,
        peak_ram_boost=2.2,
        base_net_mbps=35.0,
        storage_gb=600,
        owner_team="Legacy Ops",
    ),
]


def generate_simulated_datasets(seed: int = 42) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Generate deterministic simulated server metadata, hourly telemetry, and daily billing data."""
    rng = np.random.default_rng(seed)
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)

    # 1. Server metadata DataFrame
    servers_df = pd.DataFrame([p.to_metadata() for p in SERVER_PROFILES])

    # 2. Hourly telemetry for the past 14 days (336 hours)
    hours = 14 * 24
    timestamps = [now - timedelta(hours=(hours - 1 - i)) for i in range(hours)]

    telemetry_rows: list[dict[str, Any]] = []
    for profile in SERVER_PROFILES:
        spec = INSTANCE_CATALOG[profile.instance_type]
        storage_hourly = (profile.storage_gb * 0.08) / 730.0

        for idx, ts in enumerate(timestamps):
            hour = ts.hour
            dow = ts.weekday()
            is_weekend = dow >= 5

            # Smooth business-hours wave peaking around 14:00 UTC, trough around 04:00 UTC
            diurnal = 0.5 * (1.0 + np.sin((hour - 8) * np.pi / 12.0))
            weekend_factor = 0.62 if is_weekend else 1.0

            if profile.workload_pattern == "diurnal_prod":
                load_factor = diurnal * (0.78 if is_weekend else 1.0)
            elif profile.workload_pattern == "diurnal_heavy_night_low":
                load_factor = (diurnal**1.6) * (0.45 if is_weekend else 1.0)
            elif profile.workload_pattern == "spiky_high":
                # Rising trend + heavy business peak causing capacity pressure in recent days
                growth = 1.0 + 0.14 * (idx / hours)
                burst = 0.16 if (hour in (13, 14, 15, 19) and not is_weekend) else 0.0
                load_factor = min(1.35, diurnal * growth * weekend_factor + burst)
            elif profile.workload_pattern == "steady_db":
                load_factor = 0.55 + 0.45 * diurnal * (0.85 if is_weekend else 1.0)
            elif profile.workload_pattern == "underutilized":
                load_factor = diurnal * (0.5 if is_weekend else 0.9)
            elif profile.workload_pattern in ("idle", "zombie_spike"):
                load_factor = 0.25 * diurnal
            else:
                load_factor = diurnal

            cpu = profile.base_cpu + profile.peak_cpu_boost * load_factor + rng.normal(0, 1.8)
            ram = profile.base_ram + profile.peak_ram_boost * (0.65 * load_factor + 0.25) + rng.normal(0, 1.3)
            net = profile.base_net_mbps * (0.35 + 0.85 * load_factor) + rng.normal(0, 14.0)

            # Inject recent anomaly: runaway egress / snapshot cost on legacy-batch-exporter
            extra_egress_cost = 0.0
            if profile.workload_pattern == "zombie_spike" and idx >= hours - 48:
                net += 490.0 + rng.normal(0, 25.0)
                extra_egress_cost = 1.65 + max(0.0, rng.normal(0.25, 0.12))

            # Inject brief traffic surge on prod-auth-cluster 18h ago
            if profile.server_id == "srv-prod-auth-04" and hours - 24 <= idx <= hours - 15:
                cpu += 9.5
                ram += 7.0
                net += 240.0

            cpu = float(np.clip(cpu, 0.6, 98.5))
            ram = float(np.clip(ram, 2.5, 97.5))
            net = float(np.clip(net, 2.0, spec.network_mbps * 0.95))
            disk_iops = float(np.clip(80 + cpu * 6.5 + rng.normal(0, 25), 15, 3000))
            hourly_cost = round(spec.hourly_cost + storage_hourly + extra_egress_cost, 4)

            telemetry_rows.append(
                {
                    "timestamp": ts,
                    "server_id": profile.server_id,
                    "server_name": profile.name,
                    "environment": profile.environment,
                    "service": profile.service,
                    "cpu_pct": round(cpu, 2),
                    "ram_pct": round(ram, 2),
                    "network_mbps": round(net, 2),
                    "disk_iops": round(disk_iops, 1),
                    "hourly_cost": hourly_cost,
                    "extra_egress_cost": round(extra_egress_cost, 4),
                    "data_source": "SIMULATED",
                }
            )

    telemetry_df = pd.DataFrame(telemetry_rows)

    # 3. 30-day daily billing records across services & environments
    days = 30
    base_daily_compute = float(sum(INSTANCE_CATALOG[p.instance_type].hourly_cost * 24 for p in SERVER_PROFILES))
    base_daily_storage = float(sum((p.storage_gb * 0.08) / 30.0 for p in SERVER_PROFILES))

    daily_rows: list[dict[str, Any]] = []
    for d in range(days):
        day_date = (now - timedelta(days=(days - 1 - d))).date()
        dow = day_date.weekday()
        is_weekend = dow >= 5

        # Gentle organic growth + realistic variance
        growth = 1.0 + 0.004 * d
        ec2_cost = (base_daily_compute * 0.68) * growth * (0.97 if is_weekend else 1.0) + rng.normal(0, 1.4)
        eks_cost = (base_daily_compute * 0.16) * growth * (0.94 if is_weekend else 1.0) + rng.normal(0, 0.6)
        rds_cost = (base_daily_compute * 0.16) * (1.0 + 0.001 * d) + rng.normal(0, 0.35)
        ebs_cost = base_daily_storage + 2.4 + rng.normal(0, 0.25)
        egress_cost = (4.8 if not is_weekend else 3.2) * growth + rng.normal(0, 0.45)

        # Match the 2-day anomaly on legacy-batch-exporter + 1 minor historical spike on day 14
        anomaly_reason = None
        if d >= days - 2:
            egress_cost += 38.5 if d == days - 2 else 44.2
            anomaly_reason = "Unusual cross-region egress spike from legacy-batch-exporter (eu-west-1)"
        elif d == 13:
            ec2_cost += 22.0
            anomaly_reason = "Unscheduled staging load-test burst on EC2 Compute"

        total_cost = max(10.0, ec2_cost + eks_cost + rds_cost + ebs_cost + egress_cost)
        daily_rows.append(
            {
                "date": day_date.isoformat(),
                "day_index": d,
                "ec2_compute": round(max(0.0, ec2_cost), 2),
                "eks_kubernetes": round(max(0.0, eks_cost), 2),
                "rds_database": round(max(0.0, rds_cost), 2),
                "ebs_storage": round(max(0.0, ebs_cost), 2),
                "data_transfer_egress": round(max(0.0, egress_cost), 2),
                "total_cost": round(total_cost, 2),
                "anomaly_note_seed": anomaly_reason,
                "data_source": "SIMULATED",
            }
        )

    billing_df = pd.DataFrame(daily_rows)
    return servers_df, telemetry_df, billing_df
