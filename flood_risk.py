def assess_risk(water_level_cm, alerte_level_cm, precipitation_mm=0):
    """
    Évalue le risque d'inondation en fonction du niveau d'eau, du seuil
    d'alerte et de la pluie sur 24 h.
    Renvoie (niveau, justification) avec niveau = "Faible", "Moyen" ou "Elevé".
    """

    # Vérification des données (avant tout calcul)
    if alerte_level_cm <= 0:
        raise ValueError("Le niveau d'alerte doit être supérieur à 0 cm.")
    if water_level_cm < 0:
        raise ValueError("Le niveau d'eau ne peut pas être négatif.")
    if precipitation_mm < 0:
        raise ValueError("La précipitation ne peut pas être négative.")

    ratio = water_level_cm / alerte_level_cm

    # Niveau selon le niveau d'eau
    if ratio >= 1:
        niveau_eau = 2
    elif ratio >= 0.75:
        niveau_eau = 1
    else:
        niveau_eau = 0

    # Niveau selon la pluie
    if precipitation_mm >= 80:
        niveau_pluie = 2
    elif precipitation_mm >= 50:
        niveau_pluie = 1
    else:
        niveau_pluie = 0

    noms_niveaux = ["Faible", "Moyen", "Elevé"]
    niveau = noms_niveaux[max(niveau_eau, niveau_pluie)]

    # Justification du niveau de risque
    justification = (
        f"Niveau d'eau : {ratio*100:.0f}% du seuil d'alerte ({noms_niveaux[niveau_eau]}), "
        f"Pluie : {precipitation_mm} mm en 24h ({noms_niveaux[niveau_pluie]})."
    )
    return niveau, justification


if __name__ == "__main__":
    scenarios = [
        ("Zone calme",           30, 100,  0, "Faible"),
        ("Eau proche du seuil",  80, 100,  0, "Moyen"),
        ("Pluie moyenne",        30, 100, 60, "Moyen"),
        ("Pluie extrême",        30, 100, 95, "Elevé"),
        ("Seuil dépassé",       130, 100,  0, "Elevé"),
    ]

    for nom, eau, seuil, pluie, attendu in scenarios:
        niveau, justification = assess_risk(eau, seuil, pluie)
        resultat = "OK" if niveau == attendu else f"ERREUR (attendu {attendu})"
        print(f"{nom} : {niveau} → {resultat}")
        print(f"   {justification}")

    # Test de la vérification des données
    try:
        assess_risk(50, 0, 10)   # seuil de 0 : impossible
    except ValueError as e:
        print("Erreur attendue :", e)
