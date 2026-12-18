import json
import os
from dotenv import load_dotenv
load_dotenv()
from pathlib import Path
import requests
import random
import time
from datetime import datetime, timezone


API_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/") + "/measurements"
INTERVALLE = 10


# =================================
# ZONES SURVEILLEES
# =================================

DATA_FILE = Path(__file__).parent.parent / "dataset.json"

with open(DATA_FILE, "r", encoding="utf-8") as fichier:
    dataset = json.load(fichier)

zones_uniques = {}

for mesure in dataset["mesures"]:
    zone_id = mesure["zone_id"]

    if zone_id not in zones_uniques:
        zones_uniques[zone_id] = {
            "sensor_id": f"SIM-{zone_id}",
            "zone_id": zone_id,
            "region": mesure["region"],
            "commune": mesure["commune"],
            "quartier": mesure["quartier"],
            "latitude": mesure["latitude"],
            "longitude": mesure["longitude"],
            "alerte_level_cm": mesure["alerte_level_cm"],
            "source_zone": mesure["source_zone"]
        }

ZONES = list(zones_uniques.values())


# =================================
# SCENARIOS DE SIMULATION
# =================================

SCENARIOS = {
    "zone_calme": {
        "water_level": (10, 40),
        "precipitation": (0, 5)
    },

    "vigilance": {
        "water_level": (60, 95),
        "precipitation": (10, 30)
    },

    "danger": {
        "water_level": (100, 160),
        "precipitation": (30, 80)
    }
}


# =================================
# GENERATION D'UNE MESURE
# =================================

def generer_mesure(zone):

    scenario = random.choices(
        ["zone_calme", "vigilance", "danger"],
        weights=[60, 30, 10],
        k=1
    )[0]

    parametres = SCENARIOS[scenario]

    water_level = round(
        random.uniform(*parametres["water_level"]),
        2
    )

    precipitation = round(
        random.uniform(*parametres["precipitation"]),
        2
    )

    measurement = {
        "sensor_id": zone["sensor_id"],
        "zone_id": zone["zone_id"],

        "region": zone["region"],
        "commune": zone["commune"],
        "quartier": zone["quartier"],

        "latitude": zone["latitude"],
        "longitude": zone["longitude"],

        "scenario": scenario,
        "timestamp": datetime.now(timezone.utc).isoformat(),

        "precipitation_mm": precipitation,
        "water_level_cm": water_level,
        "alerte_level_cm": zone["alerte_level_cm"],
        "niveau_attendu": None,

        "source": "simulated",
        "source_zone": zone["source_zone"]
    }

    return measurement


# =================================
# TRANSMISSION VERS L'API
# =================================

def transmettre_mesure(measurement):

    try:
        response = requests.post(
            API_URL,
            json=measurement,
            timeout=5
        )

        response.raise_for_status()

        resultat = response.json()
        alerte = resultat.get("alert", {})

        print("\n========== SUNU ALERT ==========")
        print("Zone :", measurement["quartier"])
        print("Scénario :", measurement["scenario"])
        print("Niveau d'eau :", measurement["water_level_cm"], "cm")
        print("Précipitations :", measurement["precipitation_mm"], "mm")
        print("Seuil :", measurement["alerte_level_cm"], "cm")
        print("Transmission :", resultat["status"])

        print("Alerte :", alerte.get("alert_level"))
        print("Message :", alerte.get("message"))

        print("================================")

    except requests.exceptions.Timeout:
        print("Erreur : délai de transmission dépassé")

    except requests.exceptions.ConnectionError:
        print("Erreur : impossible de joindre l'API")

    except (requests.exceptions.RequestException, ValueError, KeyError) as error:
        print("Erreur HTTP :", error)


# =================================
# BOUCLE PRINCIPALE
# =================================

if __name__ == "__main__":

    print("SUNU ALERT - SIMULATEUR DEMARRE")

    while True:

        for zone in ZONES:

            mesure = generer_mesure(zone)

            transmettre_mesure(mesure)

        time.sleep(INTERVALLE)
