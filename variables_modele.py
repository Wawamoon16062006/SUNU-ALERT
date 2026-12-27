"""Récupère pour aujourd'hui les 4 valeurs attendues par le modèle."""
import requests                                    # pour interroger Open-Meteo


def variables_du_jour(latitude, longitude):
    commun = {"latitude": latitude, "longitude": longitude,
              "timezone": "Africa/Dakar",          # mêmes journées qu'à l'entraînement
              "past_days": 6, "forecast_days": 1}  # 6 jours passés + aujourd'hui = 7 jours

    # Pluie : un total par jour calendaire (aujourd'hui = prévision de la journée)
    r = requests.get("https://api.open-meteo.com/v1/forecast",
                     params={**commun, "daily": "precipitation_sum"}, timeout=30)
    r.raise_for_status()                           # erreur claire si la demande échoue
    pluies = [p or 0 for p in r.json()["daily"]["precipitation_sum"]]   # manquant -> 0

    # Humidité du sol 0-7 cm : moyenne des heures d'aujourd'hui
    r = requests.get("https://api.open-meteo.com/v1/ecmwf",
                     params={**commun, "hourly": "soil_moisture_0_to_7cm"}, timeout=30)
    r.raise_for_status()
    heures = r.json()["hourly"]["soil_moisture_0_to_7cm"][-24:]         # les 24 dernières = aujourd'hui
    connues = [h for h in heures if h is not None]
    humidite = sum(connues) / len(connues) if connues else 0            # comme à l'entraînement

    return {"pluie_1j": round(pluies[-1], 2),
            "pluie_3j": round(sum(pluies[-3:]), 2),
            "pluie_7j": round(sum(pluies[-7:]), 2),
            "humidite_sol": round(humidite, 3)}
