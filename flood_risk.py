def assess_risk(water_level_cm,alert_level_cm):
    """
    Évalue le risque d'inondation en fonction du niveau d'eau et du niveau d'alerte.
    Renvoie une chaîne de caractères indiquant le niveau de risque : "Elevé", "Moyen" ou "Faible".
    """

    ratio = water_level_cm / alert_level_cm
    if ratio >= 1:
        niveau = "Elevé"
        justification = f"Le niveau d'eau est à {ratio * 100:.0f} % du seuil : seuil dépassé."
    elif ratio >= 0.75:
        niveau = "Moyen"
        justification = f"Le niveau d'eau est à {ratio * 100:.0f} % du seuil : seuil proche."
    else:
        niveau = "Faible"
        justification = f"Le niveau d'eau est à {ratio * 100:.0f} % du seuil : seuil non dépassé."

    return niveau , justification

# print(assess_risk(120, 120))  # Exemple d'utilisation


if __name__ == "__main__":   # n'empêche pas d'utiliser la fonction dans d'autres contextes ou de l'importer dans d'autres modules.
    for niveau_eau in [30, 72, 100, 130]:    # ajout d'un bloc de test pour évaluer différents niveaux d'eau
        niveau, justification = assess_risk(niveau_eau, 100)
        print(niveau_eau, "→", niveau, "|", justification)
