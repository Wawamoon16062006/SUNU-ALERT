import requests
import random
import time
from datetime import datetime, timezone

API_URL = "http://127.0.0.1:8000/measurements"

while True:
    measurement = {
        "sensor_id": "SIM-01",
        "zone_id": "ZONE_TEST_A",
        "water_level_cm": round(random.uniform(20, 150), 2),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "simulated"
    }

    try:
        response = requests.post(
            API_URL,
            json=measurement,
            timeout=5
        )
        response.raise_for_status()

        print("Transmission réussie :", response.status_code)
        print(response.json())

    except requests.exceptions.Timeout:
        print("Erreur : délai de transmission dépassé")

    except requests.exceptions.ConnectionError:
        print("Erreur : impossible de joindre l'API")

    except requests.exceptions.RequestException as error:
        print("Erreur HTTP :", error)

    time.sleep(10)