def assess_risk(water_level_cm,alert_level_cm,rainfall_mm=0):
    """
    Évalue le risque d'inondation en fonction du niveau d'eau et du niveau d'alerte.
    Renvoie une chaîne de caractères indiquant le niveau de risque : "Elevé", "Moyen" ou "Faible".
    """

    ratio = water_level_cm / alert_level_cm
    # Niveau selon le niveau d'eau
    if ratio >= 1:
        niveau_eau = 2
    elif ratio >= 0.75:
        niveau_eau = 1
    else:
        niveau_eau = 0

    # Niveau selon la pluie
    if rainfall_mm >= 80:
        niveau_pluie = 2
    elif rainfall_mm >= 50:
        niveau_pluie = 1
    else:
        niveau_pluie = 0

    noms_niveaux = ["Faible", "Moyen", "Elevé"]
    niveau = noms_niveaux[max(niveau_eau, niveau_pluie)]

    # Justification du niveau de risque
    justification = (
        f"Niveau d'eau : {ratio*100:.0f}% du seuil d'alerte ({noms_niveaux[niveau_eau]}),"
        f"Pluie : {rainfall_mm} mm en 24h({noms_niveaux[niveau_pluie]})."
    )
    return niveau , justification

# print(assess_risk(120, 120))  # Exemple d'utilisation


if __name__ == "__main__":   # n'empêche pas d'utiliser la fonction dans d'autres contextes ou de l'importer dans d'autres modules.
    tests = [(30, 100, 0), (30, 100, 95), (80, 100, 50), (130, 100, 0)]
    for eau, seuil, pluie in tests:
        niveau, justification = assess_risk(eau, seuil, pluie)
        print(f"{eau} / {seuil} / {pluie} mm → {niveau} | {justification}")
