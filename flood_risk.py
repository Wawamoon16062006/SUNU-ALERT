def assess_risk(water_level_cm,alert_level_cm):
    """
    Évalue le risque d'inondation en fonction du niveau d'eau et du niveau d'alerte.
    Renvoie une chaîne de caractères indiquant le niveau de risque : "Elevé", "Moyen" ou "Faible".
    """

    ratio = water_level_cm / alert_level_cm
    if ratio >= 1:
        return "Elevé"
    elif ratio >= 0.75:
        return "Moyen"
    else:
        return "Faible"


print(assess_risk(75, 120))  # Exemple d'utilisation