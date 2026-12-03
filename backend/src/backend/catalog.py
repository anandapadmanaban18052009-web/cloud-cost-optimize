"""Cloud instance catalog and pricing reference for rightsizing and simulation."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class InstanceSpec:
    instance_type: str
    family: str  # general, compute, memory, burstable, database
    vcpu: int
    ram_gb: float
    network_mbps: int
    hourly_cost: float
    description: str

    @property
    def monthly_cost(self) -> float:
        return round(self.hourly_cost * 730, 2)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["monthly_cost"] = self.monthly_cost
        return data


INSTANCE_CATALOG: dict[str, InstanceSpec] = {
    # Burstable general purpose
    "t3.micro": InstanceSpec("t3.micro", "burstable", 2, 1.0, 500, 0.0104, "Tiny burstable dev/test"),
    "t3.small": InstanceSpec("t3.small", "burstable", 2, 2.0, 750, 0.0208, "Lightweight microservice"),
    "t3.medium": InstanceSpec("t3.medium", "burstable", 2, 4.0, 1000, 0.0416, "Standard staging & small API"),
    "t3.large": InstanceSpec("t3.large", "burstable", 2, 8.0, 1500, 0.0832, "Balanced burstable workload"),
    # General purpose
    "m5.large": InstanceSpec("m5.large", "general", 2, 8.0, 2500, 0.096, "General-purpose production node"),
    "m5.xlarge": InstanceSpec("m5.xlarge", "general", 4, 16.0, 4000, 0.192, "Mid-tier production service"),
    "m5.2xlarge": InstanceSpec("m5.2xlarge", "general", 8, 32.0, 6000, 0.384, "High-throughput cluster node"),
    # Compute optimized
    "c5.large": InstanceSpec("c5.large", "compute", 2, 4.0, 2500, 0.085, "Compute-focused API worker"),
    "c5.xlarge": InstanceSpec("c5.xlarge", "compute", 4, 8.0, 4000, 0.170, "High-CPU gateway or runner"),
    "c5.2xlarge": InstanceSpec("c5.2xlarge", "compute", 8, 16.0, 6000, 0.340, "Heavy compute & API traffic"),
    # Memory optimized
    "r5.large": InstanceSpec("r5.large", "memory", 2, 16.0, 2500, 0.126, "In-memory cache / analytics"),
    "r5.xlarge": InstanceSpec("r5.xlarge", "memory", 4, 32.0, 4000, 0.252, "Data & ML memory worker"),
    "r5.2xlarge": InstanceSpec("r5.2xlarge", "memory", 8, 64.0, 6000, 0.504, "Large analytics engine"),
    # Managed Database
    "db.t3.medium": InstanceSpec("db.t3.medium", "database", 2, 4.0, 1000, 0.068, "Managed dev/small DB"),
    "db.r5.large": InstanceSpec("db.r5.large", "database", 2, 16.0, 2500, 0.240, "Production relational DB"),
    "db.r5.xlarge": InstanceSpec("db.r5.xlarge", "database", 4, 32.0, 4000, 0.480, "High-memory production DB"),
}


def get_instance(instance_type: str) -> InstanceSpec:
    return INSTANCE_CATALOG[instance_type]


def list_catalog() -> list[dict]:
    return [spec.to_dict() for spec in INSTANCE_CATALOG.values()]
