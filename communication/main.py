
import json
from pathlib import Path
from math import radians, sin, cos, sqrt, atan2
from datetime import datetime, timezone, timedelta
from typing import Literal, Optional
from threading import RLock
from functools import wraps

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, model_validator
from flood_risk import assess_risk

from communication.notification import (
    traiter_alerte,
    obtenir_notifications,
    marquer_comme_lue
)


# ==============================
# CHARGEMENT DES DONNEES GEO
# ==============================

DATA_FILE = Path(__file__).parent.parent / "dataset.json"

try:
    with open(DATA_FILE, "r", encoding="utf-8") as file:
        zones_data = json.load(file)
    zones_mesures = zones_data.get("mesures", [])
except FileNotFoundError:
    zones_data = {}
    zones_mesures = []
    print(f"AVERTISSEMENT : fichier geographique introuvable : {DATA_FILE}")
except json.JSONDecodeError as error:
    zones_data = {}
    zones_mesures = []
    print(f"ERREUR : fichier dataset.json invalide : {error}")


app = FastAPI(
    title="SUNU ALERT - API de communication",
    description="Transmission des données de surveillance des inondations",
    version="1.3.0"
)

# Stockage temporaire des données
measurements = []
reports = []
_lock = RLock()

def synchronized(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        with _lock:
            return fn(*args, **kwargs)
    return wrapper

def utc_timestamp(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)

zone_catalog = {m['zone_id']: m for m in zones_mesures}



# ==============================
# MODELES DE DONNEES
# ==============================

class Measurement(BaseModel):
    sensor_id: str = "DATASET_SIMULATED"
    zone_id: str

    # Mesures
    water_level_cm: float = Field(ge=0, le=1000)
    precipitation_mm: Optional[float] = Field(default=None, ge=0)
    alerte_level_cm: Optional[float] = Field(default=None, ge=0)
    niveau_attendu: Optional[Literal["Faible", "Moyen", "Elevé"]] = None

    # Localisation
    region: Optional[str] = None
    commune: Optional[str] = None
    quartier: Optional[str] = None
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)

    # Informations complémentaires
    scenario: Optional[str] = None
    source_zone: Optional[str] = None

    timestamp: datetime
    source: Literal["simulated", "real"]


class Report(BaseModel):
    report_id: str
    zone_id: str
    description: str
    timestamp: datetime
    source: Literal["simulated", "real"]
    verification_status: Literal["verified", "unverified"]

    @model_validator(mode="before")
    @classmethod
    def adapter_status(cls, data):
        if isinstance(data, dict):
            data = data.copy()
            if "verification_status" not in data:
                if data.get("status") == "non verifie":
                    data["verification_status"] = "unverified"
                elif data.get("status") == "verifie":
                    data["verification_status"] = "verified"
        return data


# ==============================
# FONCTIONS DE SURVEILLANCE
# ==============================

def analyser_alerte(measurement: Measurement):
    """
    Analyse le risque d'inondation avec le modèle Data Science.
    """

    if measurement.alerte_level_cm is None or measurement.alerte_level_cm <= 0:
        return {
            "alert_triggered": False,
            "alert_level": "unknown",
            "message": "Seuil d'alerte absent ou invalide"
        }

    if measurement.precipitation_mm is None:
        if measurement.water_level_cm < measurement.alerte_level_cm:
            return {
                "alert_triggered": False,
                "alert_level": "unknown",
                "message": "Données de précipitations manquantes"
            }

    niveau, justification = assess_risk(
        measurement.water_level_cm,
        measurement.alerte_level_cm,
        measurement.precipitation_mm or 0
    )

    return {
        "alert_triggered": niveau == "Elevé",
        "alert_level": {
            "Faible": "normal",
            "Moyen": "warning",
            "Elevé": "danger"
        }[niveau],
        "message": justification
    }

def calculer_age(timestamp: datetime):
    now = datetime.now(timezone.utc)

    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)

    age = (now - timestamp).total_seconds() / 60
    return max(0, round(age, 2)) if age >= -1 else 1e12


# ==============================
# ROUTES GENERALES
# ==============================

@app.get("/")
def home():
    return {
        "system": "SUNU ALERT",
        "status": "online",
        "message": "Communication API operationnelle"
    }


@app.get("/ping")
def ping():
    return {
        "status": "ok",
        "message": "SUNU ALERT API est en ligne"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


# ==============================
# RECEPTION DES MESURES
# ==============================

@app.post("/measurements")
@synchronized
def receive_measurement(data: Measurement):

    if utc_timestamp(data.timestamp) > datetime.now(timezone.utc) + timedelta(minutes=1):
        raise HTTPException(422, "Horodatage dans le futur")
    previous = max((m for m in measurements if m.zone_id == data.zone_id), key=lambda m: utc_timestamp(m.timestamp), default=None)
    measurements.append(data)

    # Analyse du niveau d'eau
    alert = analyser_alerte(data)

    # Création éventuelle d'une notification
    notification = traiter_alerte(data, alert) if calculer_age(data.timestamp) <= 60 and (previous is None or utc_timestamp(data.timestamp) >= utc_timestamp(previous.timestamp)) else None

    return {
        "status": "success",
        "message": "Mesure reçue",
        "data": data,
        "alert": alert,
        "notification_created": notification is not None,
        "notification": notification
    }


# ==============================
# CONSULTATION DES MESURES
# ==============================

@app.get("/measurements/{zone_id}")
@synchronized
def get_measurements(zone_id: str):

    results = [
        m for m in measurements if m.zone_id == zone_id
    ]

    return {
        "zone_id": zone_id,
        "count": len(results),
        "measurements": [
            {
                "data": m,
                "alert": analyser_alerte(m)
            }
            for m in results
        ]
    }


# ==============================
# RECEPTION DES SIGNALEMENTS
# ==============================

@app.post("/reports")
@synchronized
def receive_report(data: Report):

    existing = next((r for r in reports if r.report_id == data.report_id), None)
    if existing is not None:
        if existing != data:
            raise HTTPException(409, "Identifiant de signalement déjà utilisé")
        return {"status": "success", "message": "Signalement déjà reçu", "data": existing}
    reports.append(data)

    return {
        "status": "success",
        "message": "Signalement reçu",
        "data": data
    }


# ==============================
# CONSULTATION DES SIGNALEMENTS
# ==============================

@app.get("/reports/{zone_id}")
@synchronized
def get_reports(zone_id: str):

    results = [
        r for r in reports if r.zone_id == zone_id
    ]

    return {
        "zone_id": zone_id,
        "count": len(results),
        "reports": results
    }


# ==============================
# LISTE DE TOUTES LES ZONES
# ==============================

@app.get("/zones")
@synchronized
def get_all_zones():

    zone_ids = sorted(
        {m.zone_id for m in measurements}
        | {r.zone_id for r in reports}
        | set(zone_catalog)
    )

    zones = []

    for zone_id in zone_ids:

        zone_measurements = [
            m for m in measurements
            if m.zone_id == zone_id
        ]

        latest = max(
            zone_measurements,
            key=lambda m: utc_timestamp(m.timestamp),
            default=None
        )

        age_minutes = (
            calculer_age(latest.timestamp)
            if latest else None
        )

        is_fresh = (
            age_minutes is not None and age_minutes <= 60
        )

        alert = (
            analyser_alerte(latest)
            if latest else None
        )

        zones.append({
            "zone_id": zone_id,
            "measurement_count": len(zone_measurements),

            "region": latest.region if latest and latest.region is not None else zone_catalog.get(zone_id, {}).get("region"),
            "commune": latest.commune if latest and latest.commune is not None else zone_catalog.get(zone_id, {}).get("commune"),
            "quartier": latest.quartier if latest and latest.quartier is not None else zone_catalog.get(zone_id, {}).get("quartier"),
            "latitude": latest.latitude if latest and latest.latitude is not None else zone_catalog.get(zone_id, {}).get("latitude"),
            "longitude": latest.longitude if latest and latest.longitude is not None else zone_catalog.get(zone_id, {}).get("longitude"),

            "latest_water_level_cm": (
                latest.water_level_cm if latest else None
            ),
            "precipitation_mm": (
                latest.precipitation_mm if latest else None
            ),
            "alerte_level_cm": (
                latest.alerte_level_cm if latest else None
            ),
            "latest_timestamp": (
                latest.timestamp if latest else None
            ),
            "latest_sensor_id": (
                latest.sensor_id if latest else None
            ),

            "latest_measurement_age_minutes": age_minutes,
            "data_fresh": is_fresh,
            "alert": alert,

            "message": (
                "Données récentes disponibles"
                if is_fresh
                else "Aucune mesure récente : prudence"
            )
        })

    return {
        "total_zones": len(zones),
        "zones": zones
    }


# ==============================
# CONSULTATION DES ALERTES
# ==============================

@app.get("/alerts")
@synchronized
def get_alerts():

    triggered_alerts = []
    latest_by_zone = {}

    for m in measurements:
        if m.zone_id not in latest_by_zone or utc_timestamp(m.timestamp) > utc_timestamp(latest_by_zone[m.zone_id].timestamp):
            latest_by_zone[m.zone_id] = m

    for measurement in latest_by_zone.values():
        if calculer_age(measurement.timestamp) > 60:
            continue

        alert = analyser_alerte(measurement)

        if alert["alert_triggered"]:

            triggered_alerts.append({
                "zone_id": measurement.zone_id,
                "region": measurement.region,
                "commune": measurement.commune,
                "quartier": measurement.quartier,
                "latitude": measurement.latitude,
                "longitude": measurement.longitude,
                "water_level_cm": measurement.water_level_cm,
                "alerte_level_cm": measurement.alerte_level_cm,
                "timestamp": measurement.timestamp,
                "source": measurement.source,
                "alert": alert
            })

    return {
        "total_alerts": len(triggered_alerts),
        "alerts": triggered_alerts
    }


# ==============================
# DONNEES DESTINEES A L'AGENT IA
# ==============================

@app.get("/agent-input/{zone_id}")
@synchronized
def get_agent_input(zone_id: str):

    zone_measurements = [
        m for m in measurements
        if m.zone_id == zone_id
    ]

    zone_reports = [
        r for r in reports
        if r.zone_id == zone_id
    ]

    latest = max(
        zone_measurements,
        key=lambda m: utc_timestamp(m.timestamp),
        default=None
    )

    age_minutes = (
        calculer_age(latest.timestamp)
        if latest else None
    )

    is_fresh = (
        age_minutes is not None and age_minutes <= 60
    )

    return {
        "zone_id": zone_id,
        "measurements": zone_measurements,
        "reports": zone_reports,
        "latest_measurement_age_minutes": age_minutes,
        "data_fresh": is_fresh,
        "alert": (
            analyser_alerte(latest)
            if latest else None
        ),
        "message": (
            "Données disponibles"
            if is_fresh
            else "Aucune mesure récente : prudence"
        )
    }


# ==============================
# GESTION DES NOTIFICATIONS
# ==============================

@app.get("/notifications")
@synchronized
def get_notifications():

    return obtenir_notifications()


@app.patch("/notifications/{notification_id}/read")
@synchronized
def read_notification(notification_id: str):

    success = marquer_comme_lue(notification_id)

    if not success:
        raise HTTPException(
            status_code=404,
            detail="Notification introuvable"
        )

    return {
        "status": "success",
        "message": "Notification marquée comme lue"
    }


# ==============================
# GEOLOCALISATION DES ZONES
# ==============================

def calculer_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calcule la distance en kilometres entre deux coordonnees GPS."""
    rayon_terre = 6371.0

    lat1_rad = radians(lat1)
    lon1_rad = radians(lon1)
    lat2_rad = radians(lat2)
    lon2_rad = radians(lon2)

    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad

    a = (
        sin(dlat / 2) ** 2
        + cos(lat1_rad) * cos(lat2_rad) * sin(dlon / 2) ** 2
    )

    # Protection contre de tres petits ecarts numeriques.
    a = min(1.0, max(0.0, a))
    c = 2 * atan2(sqrt(a), sqrt(1 - a))

    return rayon_terre * c


@app.get("/nearby-zones")
def rechercher_zones_proches(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    radius_km: float = Query(default=5, gt=0, le=500)
):
    """
    Recherche les quartiers proches d'une position GPS.
    Les scenarios retournes sont des donnees de simulation.
    """

    if not zones_mesures:
        raise HTTPException(
            status_code=503,
            detail=(
                "Les donnees geographiques sont indisponibles. "
                "Verifiez dataset.json."
            )
        )

    zones = {}

    for mesure in zones_mesures:
        # Ignorer les lignes sans coordonnees exploitables.
        lat_zone = mesure.get("latitude")
        lon_zone = mesure.get("longitude")

        if lat_zone is None or lon_zone is None:
            continue

        distance = calculer_distance(
            latitude,
            longitude,
            float(lat_zone),
            float(lon_zone)
        )

        if distance > radius_km:
            continue

        zone_id = mesure["zone_id"]

        if zone_id not in zones:
            zones[zone_id] = {
                "zone_id": zone_id,
                "region": mesure.get("region"),
                "commune": mesure.get("commune"),
                "quartier": mesure.get("quartier"),
                "latitude": lat_zone,
                "longitude": lon_zone,
                "distance_km": round(distance, 2),
                "scenarios": {}
            }

        scenario = mesure.get("scenario") or "non_precise"
        ancienne = zones[zone_id]["scenarios"].get(scenario)

        # Garder l'enregistrement le plus recent pour chaque scenario.
        if ancienne is None or str(mesure.get("timestamp", "")) > str(
            ancienne.get("timestamp", "")
        ):
            zones[zone_id]["scenarios"][scenario] = {
                "water_level_cm": mesure.get("water_level_cm"),
                "alerte_level_cm": mesure.get("alerte_level_cm"),
                "precipitation_mm": mesure.get("precipitation_mm"),
                "timestamp": mesure.get("timestamp"),
                "source": mesure.get("source", "simulated")
            }

    resultats = sorted(
        zones.values(),
        key=lambda zone: zone["distance_km"]
    )

    return {
        "status": "success",
        "position": {
            "latitude": latitude,
            "longitude": longitude
        },
        "radius_km": radius_km,
        "total_zones": len(resultats),
        "data_type": "simulated",
        "warning": zones_data.get(
            "avertissement",
            "Ces donnees sont des simulations et ne constituent pas une alerte officielle."
        ),
        "zones": resultats
    }
