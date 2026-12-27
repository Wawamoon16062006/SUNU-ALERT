"""Contrôle les valeurs avant d'appeler le modèle. Ne modifie ni le modèle ni les données."""
import math                                           # pour repérer les valeurs non numériques
from modele_risque import predire_risque              # la fonction existante

SEUIL_PLUIE_3J = 50   # mm : règle de sécurité CHOISIE par l'équipe, pas apprise par le modèle


def predire_sur(pluie_1j, pluie_3j, pluie_7j, humidite_sol):
    valeurs = [pluie_1j, pluie_3j, pluie_7j, humidite_sol]
    # 1) chaque valeur doit être un vrai nombre, positif ou nul
    for v in valeurs:
        if v is None or not math.isfinite(v) or v < 0:
            raise ValueError("Valeur manquante, non numérique ou négative")
    # 2) la pluie sur 3 jours contient celle du jour, et celle sur 7 jours contient les 3 jours
    if not pluie_1j <= pluie_3j <= pluie_7j:
        raise ValueError("Il faut pluie_1j <= pluie_3j <= pluie_7j")
    # 3) humidité en m3/m3 : entre 0 et 1 (35 serait sans doute un pourcentage)
    if humidite_sol > 1:
        raise ValueError("humidite_sol doit être entre 0 et 1 (m3/m3)")

    resultat = predire_risque(pluie_1j, pluie_3j, pluie_7j, humidite_sol)   # le modèle répond

    # 4) filet de sécurité : après une forte pluie récente, jamais "faible"
    if pluie_3j >= SEUIL_PLUIE_3J and resultat["niveau_risque"] == "faible":
        resultat.update(niveau_risque="moyen", action="surveiller", source="regle_securite")
    return resultat
