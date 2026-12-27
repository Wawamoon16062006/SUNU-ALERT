from mysql.connector import Error, IntegrityError
from db_et_outils import connexion_mysql

import json
from pathlib import Path
from math import radians, sin, cos, sqrt, atan2
from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from communication.auth import router as comptes_router, utilisateur_connecte
from communication.assistance import router as assistance_router
from communication.outils_api import router as outils_router
from communication.notification import (
    traiter_alerte,
    obtenir_notifications,
    marquer_comme_lue
)


# ==============================
# CHARGEMENT DES DONNEES GEO
# ==============================

DATA_FILE = Path(__file__).parent / "data" / "zones.json"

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
    print(f"ERREUR : fichier zones.json invalide : {error}")


app = FastAPI(
    title="SUNU ALERT - API de communication",
    description="Transmission des données de surveillance des inondations",
    version="1.6.0"
)

app.include_router(comptes_router)
app.include_router(assistance_router)
app.include_router(outils_router)

# Stockage temporaire des données
# Les mesures et les signalements sont enregistres dans MySQL


# ==============================
# MODELES DE DONNEES
# ==============================

class Measurement(BaseModel):
    sensor_id: str
    zone_id: str

    # Mesures
    water_level_cm: float = Field(ge=0, le=1000)
    precipitation_mm: Optional[float] = Field(default=None, ge=0)
    alerte_level_cm: Optional[float] = Field(default=None, ge=0)
    niveau_attendu: Optional[str] = None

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
    quartier_id: int
    zone_id: str = Field(min_length=1, max_length=50)
    description: str = Field(min_length=1, max_length=5000)
    source: Literal["simulated", "real"]


# ==============================
# ACCES MYSQL : SIGNALEMENTS
# ==============================

def executer_sql(requete: str, valeurs: tuple = (), ecriture: bool = False):
    """Execute une requete parametree et ferme toujours la connexion."""
    connexion = None
    try:
        connexion = connexion_mysql()
        if connexion is None:
            raise HTTPException(
                status_code=503,
                detail="Base de donnees indisponible"
            )
        curseur = connexion.cursor(dictionary=True)
        curseur.execute(requete, valeurs)
        if ecriture:
            connexion.commit()
            return curseur.lastrowid
        return curseur.fetchall()
    except IntegrityError:
        raise HTTPException(
            status_code=400,
            detail="Utilisateur ou quartier inexistant"
        )
    except Error as erreur:
        print(f"ERREUR MySQL : {erreur}")
        raise HTTPException(
            status_code=503,
            detail="Base de donnees indisponible"
        )
    finally:
        if connexion is not None and connexion.is_connected():
            connexion.close()


CHAMPS_MESURE = (
    "sensor_id", "zone_id", "water_level_cm", "precipitation_mm",
    "alerte_level_cm", "niveau_attendu", "region", "commune", "quartier",
    "latitude", "longitude", "scenario", "source_zone", "timestamp", "source"
)
COLONNES_MESURE = ", ".join(f"`{champ}`" for champ in CHAMPS_MESURE)


def enregistrer_mesure(mesure: Measurement):
    valeurs = mesure.model_dump()

    # Les dates sont stockees en UTC
    moment = valeurs["timestamp"]
    if moment.tzinfo is not None:
        moment = moment.astimezone(timezone.utc).replace(tzinfo=None)
    valeurs["timestamp"] = moment

    marques = ", ".join(["%s"] * len(CHAMPS_MESURE))
    executer_sql(
        f"INSERT INTO mesures_capteurs ({COLONNES_MESURE}) VALUES ({marques})",
        tuple(valeurs[champ] for champ in CHAMPS_MESURE),
        ecriture=True
    )


def lire_mesures(zone_id: Optional[str] = None):
    requete = f"SELECT {COLONNES_MESURE} FROM mesures_capteurs"
    valeurs = ()
    if zone_id is not None:
        requete += " WHERE zone_id = %s"
        valeurs = (zone_id,)

    mesures = []
    for ligne in executer_sql(requete + " ORDER BY `timestamp`", valeurs):
        ligne["timestamp"] = ligne["timestamp"].replace(tzinfo=timezone.utc)
        mesures.append(Measurement(**ligne))
    return mesures


def lire_signalements(zone_id: str):
    """Signalements d'une zone, sans ceux qui ont ete rejetes."""
    lignes = executer_sql(
        """
        SELECT id, zone_id, quartier_id, description, statut,
               date_signalement, source
        FROM signalements
        WHERE zone_id = %s AND statut <> 'rejete'
        ORDER BY date_signalement DESC
        """,
        (zone_id,)
    )
    return [
        {
            "report_id": str(ligne["id"]),
            "zone_id": ligne["zone_id"],
            "quartier_id": ligne["quartier_id"],
            "description": ligne["description"],
            "timestamp": ligne["date_signalement"],
            "source": ligne["source"],
            "verification_status": (
                "verified" if ligne["statut"] == "valide" else "unverified"
            )
        }
        for ligne in lignes
    ]


# ==============================
# FONCTIONS DE SURVEILLANCE
# ==============================

def analyser_alerte(measurement: Measurement):
    """
    Compare le niveau d'eau au seuil d'alerte.
    Cette logique est une simulation de surveillance.
    """

    if measurement.alerte_level_cm is None:
        return {
            "alert_triggered": False,
            "alert_level": "unknown",
            "message": "Seuil d'alerte non renseigné"
        }

    if measurement.water_level_cm >= measurement.alerte_level_cm:
        return {
            "alert_triggered": True,
            "alert_level": "danger",
            "message": "ALERTE : seuil d'eau atteint ou dépassé"
        }

    return {
        "alert_triggered": False,
        "alert_level": "normal",
        "message": "Niveau d'eau inférieur au seuil d'alerte"
    }


def calculer_age(timestamp: datetime):
    now = datetime.now(timezone.utc)

    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)

    return max(
        0,
        round((now - timestamp).total_seconds() / 60, 2)
    )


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
def receive_measurement(data: Measurement):

    # Analyse du niveau d'eau
    alert = analyser_alerte(data)

    # Création éventuelle d'une notification
    notification = traiter_alerte(data, alert)

    # L'alerte est traitee avant l'enregistrement : une panne de la base
    # ne doit pas la bloquer.
    try:
        enregistrer_mesure(data)
        enregistree = True
    except HTTPException:
        enregistree = False

    return {
        "status": "success",
        "message": "Mesure reçue",
        "saved": enregistree,
        "data": data,
        "alert": alert,
        "notification_created": notification is not None,
        "notification": notification
    }


# ==============================
# CONSULTATION DES MESURES
# ==============================

@app.get("/measurements/{zone_id}")
def get_measurements(zone_id: str):

    results = lire_mesures(zone_id)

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
def receive_report(
    data: Report,
    compte: dict = Depends(utilisateur_connecte)
):

    nouvel_id = executer_sql(
        """
        INSERT INTO signalements
            (utilisateur_id, quartier_id, zone_id, description, source)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (compte["id"], data.quartier_id, data.zone_id,
         data.description, data.source),
        ecriture=True
    )

    return {
        "status": "success",
        "message": "Signalement enregistré",
        "report_id": str(nouvel_id),
        "data": data
    }


# ==============================
# CONSULTATION DES SIGNALEMENTS
# ==============================

@app.get("/reports/{zone_id}")
def get_reports(zone_id: str):

    results = lire_signalements(zone_id)

    return {
        "zone_id": zone_id,
        "count": len(results),
        "reports": results
    }


# ==============================
# LISTE DE TOUTES LES ZONES
# ==============================

@app.get("/zones")
def get_all_zones():

    measurements = lire_mesures()

    zone_ids = sorted(
        {m.zone_id for m in measurements}
        | {
            ligne["zone_id"]
            for ligne in executer_sql(
                "SELECT DISTINCT zone_id FROM signalements "
                "WHERE zone_id IS NOT NULL AND statut <> 'rejete'"
            )
        }
    )

    zones = []

    for zone_id in zone_ids:

        zone_measurements = [
            m for m in measurements
            if m.zone_id == zone_id
        ]

        latest = max(
            zone_measurements,
            key=lambda m: m.timestamp,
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

            "region": latest.region if latest else None,
            "commune": latest.commune if latest else None,
            "quartier": latest.quartier if latest else None,
            "latitude": latest.latitude if latest else None,
            "longitude": latest.longitude if latest else None,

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
def get_alerts():

    triggered_alerts = []

    for measurement in lire_mesures():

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
def get_agent_input(zone_id: str):

    zone_measurements = lire_mesures(zone_id)

    zone_reports = lire_signalements(zone_id)

    latest = max(
        zone_measurements,
        key=lambda m: m.timestamp,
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
def get_notifications():

    return obtenir_notifications()


@app.patch("/notifications/{notification_id}/read")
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
                "Verifiez communication/data/zones.json."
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
