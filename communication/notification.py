
from datetime import datetime, timezone
from uuid import uuid4
from threading import RLock
from functools import wraps
from copy import deepcopy

_lock = RLock()
def synchronized(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        with _lock:
            return fn(*args, **kwargs)
    return wrapper

# Stockage temporaire des notifications
notifications = []

# Zones actuellement en situation de danger
active_alerts = {}


@synchronized
def traiter_alerte(measurement, alert):
    """
    Crée une notification lorsqu'une zone entre
    pour la première fois en situation de danger.
    """

    zone_id = measurement.zone_id

    if alert["alert_triggered"]:

        if zone_id not in active_alerts:

            notification = {
                "notification_id": str(uuid4()),
                "zone_id": zone_id,
                "region": measurement.region,
                "commune": measurement.commune,
                "quartier": measurement.quartier,
                "water_level_cm": measurement.water_level_cm,
                "alerte_level_cm": measurement.alerte_level_cm,
                "severity": "danger",
                "message": (
                    f"Risque de montée des eaux détecté à "
                    f"{measurement.quartier or zone_id}."
                ),
                "source": measurement.source,
                "timestamp": datetime.now(timezone.utc),
                "read": False
            }

            notifications[:] = [
                n for n in notifications
                if n["zone_id"] != zone_id
            ]

            notifications.append(notification)
            active_alerts[zone_id] = True

            return notification

    elif alert.get("alert_level") != "unknown":
        active_alerts.pop(zone_id, None)

    return None


@synchronized
def obtenir_notifications():

    return {
        "total": len(notifications),
        "unread": sum(
            1 for n in notifications if not n["read"]
        ),
        "notifications": deepcopy(notifications)
    }


@synchronized
def marquer_comme_lue(notification_id):

    for notification in notifications:

        if notification["notification_id"] == notification_id:
            notification["read"] = True
            return True

    return False
