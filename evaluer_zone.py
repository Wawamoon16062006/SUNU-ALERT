"""
Relie le dataset du Membre 2 à assess_risk().

evaluer_zone("Jaxaay 1") cherche la zone dans le dataset, prend sa mesure
la plus récente, appelle assess_risk() et renvoie un texte lisible.
L'agent IA du Membre 3 pourra appeler cette fonction comme un outil.
"""
import json
import unicodedata
from pathlib import Path

from flood_risk import assess_risk

CHEMIN_DATASET = Path(__file__).parent / "dataset.json"


def _simplifier(texte):
    """minuscules + sans accents + sans tirets : 'Médina Gounass' devient 'medina gounass'."""
    texte = unicodedata.normalize("NFD", str(texte).lower())
    texte = "".join(c for c in texte if unicodedata.category(c) != "Mn")
    return " ".join(texte.replace("_", " ").replace("-", " ").split())


def charger_mesures(chemin=CHEMIN_DATASET):
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)["mesures"]


def chercher_zone(nom, mesures):
    """Renvoie la liste des zone_id qui correspondent au nom demandé."""
    recherche = _simplifier(nom)
    if not recherche:
        return {}
    exacts, communes = {}, {}
    for m in mesures:
        zid, quartier = m["zone_id"], m["quartier"]
        if recherche in (_simplifier(zid), _simplifier(quartier)):
            exacts[zid] = quartier
        if recherche == _simplifier(m["commune"]):
            communes[zid] = quartier
    return exacts or communes


def evaluer_zone(nom_zone, scenario=None, chemin=CHEMIN_DATASET):
    """Évalue le risque d'inondation d'une zone à partir de sa mesure la plus récente.

    scenario (facultatif) : "zone_calme", "eau_proche_seuil", "pluie_moyenne",
    "pluie_extreme" ou "seuil_depasse". Utile pour la démo, car dans le dataset
    tous les scénarios d'une zone utilisent les mêmes heures (12h à 15h).
    """
    try:
        mesures = charger_mesures(chemin)
    except FileNotFoundError:
        return "Erreur : fichier de données introuvable."

    zones = chercher_zone(nom_zone, mesures)
    if not zones:
        return f"Aucune zone trouvée pour « {nom_zone} »."
    if len(zones) > 1:
        liste = ", ".join(sorted(set(zones.values()))[:8])
        return f"Plusieurs zones correspondent à « {nom_zone} » : {liste}. Précisez le quartier."

    zone_id = next(iter(zones))
    
    if not scenario:
        return (
            f"Zone : {zones[zone_id]} ({zone_id}). "
            "Aucun scénario de simulation précisé. "
            "Pour connaître la situation actuelle, consultez les mesures de l'API. "
            "Pour une simulation, précisez un scénario."
        )
    scenario = _simplifier(scenario).replace(" ", "_")
    candidates = [m for m in mesures if m["zone_id"] == zone_id
                  and (scenario is None or m["scenario"] == scenario)]
    if not candidates:
        return f"Aucune mesure pour la zone {zone_id} avec le scénario « {scenario} »."
    # mesure la plus récente ; à heure égale, la dernière du fichier
    derniere = max(enumerate(candidates), key=lambda c: (c[1]["timestamp"], c[0]))[1]

    niveau, justification = assess_risk(
        derniere["water_level_cm"], derniere["alerte_level_cm"], derniere["precipitation_mm"]
    )
    return (
        f"Zone : {derniere['quartier']} ({derniere['commune']}) | "
        f"Mesure du {derniere['timestamp']} (données simulées, scénario : {derniere['scenario']})\n"
        f"Niveau de vigilance : {niveau}\n"
        f"{justification}"
    )


if __name__ == "__main__":
    print(evaluer_zone("Jaxaay 1"))
    print()
    print(evaluer_zone("Jaxaay 1", scenario="pluie_extreme"))
    print()
    print(evaluer_zone("Médina Gounass", scenario="eau_proche_seuil"))
    print()
    print(evaluer_zone("zzz"))