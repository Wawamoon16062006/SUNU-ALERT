
import requests
import random
import time
from datetime import datetime, timezone


API_URL = "http://127.0.0.1:8000/measurements"
INTERVALLE = 10


# =================================
# ZONES SURVEILLEES
# =================================

ZONES = [
    {
        "sensor_id": "SIM-JAXAAY-01",
        "zone_id": "DAKAR_JAXAAY_1",
        "region": "Dakar",
        "commune": "Keur Massar",
        "quartier": "Jaxaay 1",
        "latitude": 14.78,
        "longitude": -17.31,
        "alerte_level_cm": 100,
        "source_zone": "RAPPORT_2020"
    }
]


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

    except requests.exceptions.RequestException as error:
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
