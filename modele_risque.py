"""Fonction à appeler par l'agent : predire_risque(...)"""
from pathlib import Path
import joblib
import pandas as pd

SEUIL_MOYEN, SEUIL_ELEVE = 0.5, 0.9
_modele = None

def predire_risque(pluie_1j, pluie_3j, pluie_7j, humidite_sol):
    global _modele
    if _modele is None:
        _modele = joblib.load(Path(__file__).resolve().parent / "modele_inondation.joblib")
    x = pd.DataFrame([{"pluie_1j": pluie_1j, "pluie_3j": pluie_3j,
                       "pluie_7j": pluie_7j, "humidite_sol": humidite_sol}])
    score = float(_modele.predict_proba(x)[0, 1])
    if score >= SEUIL_ELEVE:
        niveau, action = "eleve", "alerter"
    elif score >= SEUIL_MOYEN:
        niveau, action = "moyen", "surveiller"
    else:
        niveau, action = "faible", "aucune"
    # "probabilite" garde le nom de la base, mais c'est un score de risque
    return {"niveau_risque": niveau, "probabilite": round(score, 2),
            "action": action, "source": "modele_risque_v1"}

if __name__ == "__main__":
    print("Jour sec   :", predire_risque(0, 0, 0, 0.05))
    print("Forte pluie:", predire_risque(60, 80, 100, 0.35))
