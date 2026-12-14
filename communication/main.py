from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(
    title="SUNU ALERT - API de communication",
    description="Transmission des données de surveillance des inondations",
    version="1.0.0"
)

measurements = []
reports = []


class Measurement(BaseModel):
    sensor_id: str
    zone_id: str
    water_level_cm: float = Field(ge=0, le=1000)
    timestamp: datetime
    source: Literal["simulated", "real"]


class Report(BaseModel):
    report_id: str
    zone_id: str
    description: str
    timestamp: datetime
    source: Literal["simulated", "real"]
    verification_status: Literal["verified", "unverified"]


@app.get("/")
def home():
    return {
        "system": "SUNU ALERT",
        "status": "online",
        "message": "Communication API operationnelle"
    }


@app.get("/ping")
def ping():
    return {"status": "ok", "message": "SUNU ALERT API est en ligne"}


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/measurements")
def receive_measurement(data: Measurement):
    measurements.append(data)
    return {"status": "success", "message": "Mesure reçue", "data": data}


@app.get("/measurements/{zone_id}")
def get_measurements(zone_id: str):
    results = [m for m in measurements if m.zone_id == zone_id]
    return {
        "zone_id": zone_id,
        "count": len(results),
        "measurements": results
    }


@app.post("/reports")
def receive_report(data: Report):
    reports.append(data)
    return {"status": "success", "message": "Signalement reçu", "data": data}


@app.get("/reports/{zone_id}")
def get_reports(zone_id: str):
    results = [r for r in reports if r.zone_id == zone_id]
    return {
        "zone_id": zone_id,
        "count": len(results),
        "reports": results
    }


@app.get("/agent-input/{zone_id}")
def get_agent_input(zone_id: str):
    zone_measurements = [
        m for m in measurements if m.zone_id == zone_id
    ]
    zone_reports = [
        r for r in reports if r.zone_id == zone_id
    ]

    latest = max(
        zone_measurements,
        key=lambda m: m.timestamp,
        default=None
    )

    age_minutes = None
    is_fresh = False

    if latest:
        now = datetime.now(timezone.utc)
        timestamp = latest.timestamp

        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)

        age_minutes = max(
            0,
            round((now - timestamp).total_seconds() / 60, 2)
        )
        is_fresh = age_minutes <= 60

    return {
        "zone_id": zone_id,
        "measurements": zone_measurements,
        "reports": zone_reports,
        "latest_measurement_age_minutes": age_minutes,
        "data_fresh": is_fresh,
        "message": (
            "Données disponibles"
            if is_fresh
            else "Aucune mesure récente : prudence"
        )
    }