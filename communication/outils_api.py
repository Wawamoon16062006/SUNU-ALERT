"""Outils de l'agent SUNU : get_location et get_meteo."""

import json
import unicodedata
from datetime import datetime, timedelta, timezone
from math import asin, cos, radians, sin, sqrt
from typing import Optional
from urllib.parse import urlencode
from urllib.request import urlopen

from fastapi import APIRouter, HTTPException, Query

from communication.assistance import sql

router = APIRouter(prefix="/outils", tags=["Outils de l'agent"])

METEO_URL = "https://api.open-meteo.com/v1/forecast"


def distance_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(radians, (lat1, lon1, lat2, lon2))
    a = (sin((lat2 - lat1) / 2) ** 2
         + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2)
    return 6371 * 2 * asin(min(1.0, sqrt(a)))


def sans_accents(nom):
    texte = unicodedata.normalize("NFD", nom.casefold().replace("-", " "))
    return " ".join("".join(
        c for c in texte if unicodedata.category(c) != "Mn").split())


@router.get("/location")
def get_location(
    quartier: Optional[str] = None,
    latitude: Optional[float] = Query(default=None, ge=-90, le=90),
    longitude: Optional[float] = Query(default=None, ge=-180, le=180)
):
    """Trouve un quartier par son nom ou par la position GPS."""
    par_nom = bool(quartier)
    if not par_nom and (latitude is None or longitude is None):
        raise HTTPException(400, "Donnez un quartier, ou latitude et longitude")

    lignes = sql("SELECT id, nom, latitude, longitude FROM quartiers")
    if not lignes:
        raise HTTPException(404, "Aucun quartier enregistre")

    distance = None
    if par_nom:
        trouves = [q for q in lignes
                   if sans_accents(q["nom"]) == sans_accents(quartier)]
        if not trouves:
            noms = ", ".join(sorted(q["nom"] for q in lignes))
            raise HTTPException(404, f"Quartier inconnu. Disponibles : {noms}")
        choix = trouves[0]
    else:
        choix = min(lignes, key=lambda q: distance_km(
            latitude, longitude,
            float(q["latitude"]), float(q["longitude"])))
        distance = round(distance_km(
            latitude, longitude,
            float(choix["latitude"]), float(choix["longitude"])), 2)
        if distance > 10:
            raise HTTPException(404, "Aucun quartier suivi a moins de 10 km")

    return {
        "quartier_id": choix["id"],
        "quartier": choix["nom"],
        "latitude": float(choix["latitude"]),
        "longitude": float(choix["longitude"]),
        "distance_km": distance
    }


def somme(valeurs):
    """Renvoie None s'il manque une donnee, jamais un faux zero."""
    if not valeurs or any(v is None for v in valeurs):
        return None
    return round(sum(valeurs), 1)


@router.get("/meteo")
def get_meteo(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180)
):
    parametres = urlencode({
        "latitude": latitude,
        "longitude": longitude,
        "hourly": "precipitation,relative_humidity_2m",
        "past_days": 3,
        "forecast_days": 3,
        "timezone": "UTC"
    })
    try:
        with urlopen(f"{METEO_URL}?{parametres}", timeout=10) as reponse:
            horaire = json.load(reponse)["hourly"]
        maintenant = datetime.now(timezone.utc).replace(
            minute=0, second=0, microsecond=0, tzinfo=None)
        i = horaire["time"].index(maintenant.strftime("%Y-%m-%dT%H:%M"))
        pluie = horaire["precipitation"]
        humidite = horaire["relative_humidity_2m"][i]
    except (OSError, ValueError, KeyError, IndexError) as erreur:
        print(f"ERREUR meteo : {erreur}")
        raise HTTPException(503, "Service meteo indisponible")

    # La pluie d'une heure donnee couvre l'heure qui la precede.
    return {
        "pluie_24h_mm": somme(pluie[i - 23:i + 1]),
        "pluie_72h_mm": somme(pluie[i - 71:i + 1]),
        "humidite_pct": humidite,
        "prevision_pluie_24h_mm": somme(pluie[i + 1:i + 25]),
        "heure_utc": maintenant.isoformat() + "Z",
        "source": "Open-Meteo (estimation de modele, pas un capteur)"
    }