"""SUNU ALERT : fabrique dataset.json (données 100 % fictives) et simule une montée des eaux.

python simulateur.py                  -> crée le fichier et affiche Keur Massar
python simulateur.py --commune Matam  -> choisit la commune affichée en direct
"""
import json                                   # écrire le fichier JSON
import sys                                    # lire les options tapées
import time                                   # faire des pauses
from datetime import datetime, timedelta      # gérer les heures

# Sources qui justifient le choix des communes
SOURCES = {
    "PGIIS": "https://www.leral.net/Cartographie-des-zones-a-risque-d-inondations-29-villes-repertoriees-a-travers-le-Senegal_a359205.html",
    "PRESSE_2025": "https://fr.allafrica.com/stories/202512170553.html",
}

# (région, commune, latitude, longitude, source) ; coordonnées approximatives
COMMUNES = [
    ("Dakar", "Dakar", 14.69, -17.45, "PGIIS"),
    ("Dakar", "Keur Massar", 14.78, -17.31, "PRESSE_2025"),
    ("Thiès", "Thiès", 14.79, -16.93, "PGIIS"),
    ("Thiès", "Mbour", 14.42, -16.96, "PGIIS"),
    ("Diourbel", "Diourbel", 14.66, -16.23, "PGIIS"),
    ("Diourbel", "Touba", 14.86, -15.88, "PRESSE_2025"),
    ("Fatick", "Fatick", 14.34, -16.41, "PGIIS"),
    ("Kaolack", "Kaolack", 14.15, -16.07, "PGIIS"),
    ("Kaffrine", "Kaffrine", 14.11, -15.55, "PGIIS"),
    ("Kaffrine", "Koungheul", 13.98, -14.80, "PGIIS"),
    ("Louga", "Louga", 15.62, -16.22, "PGIIS"),
    ("Louga", "Linguère", 15.39, -15.12, "PGIIS"),
    ("Saint-Louis", "Saint-Louis", 16.02, -16.49, "PGIIS"),
    ("Saint-Louis", "Podor", 16.65, -14.96, "PGIIS"),
    ("Matam", "Matam", 15.66, -13.26, "PGIIS"),
    ("Tambacounda", "Tambacounda", 13.77, -13.67, "PGIIS"),
    ("Tambacounda", "Bakel", 14.90, -12.46, "PGIIS"),
    ("Kédougou", "Kédougou", 12.56, -12.17, "PGIIS"),
    ("Kolda", "Kolda", 12.89, -14.94, "PGIIS"),
    ("Sédhiou", "Sédhiou", 12.71, -15.56, "PRESSE_2025"),
    ("Ziguinchor", "Ziguinchor", 12.57, -16.27, "PGIIS"),
]

# Pluie fictive (mm par heure) pendant la montée, selon la situation inventée
MONTEES = {
    "calme":   [1, 3, 4, 2],      # reste en alerte faible
    "moyenne": [4, 12, 10, 6],    # monte jusqu'à moyen
    "forte":   [8, 20, 18, 10],   # monte jusqu'à eleve
}

# Choix ARBITRAIRE pour la démo : ce n'est pas un classement de vulnérabilité
FORTES = ["Keur Massar", "Touba", "Kaolack", "Matam", "Ziguinchor"]
MOYENNES = ["Dakar", "Thiès", "Diourbel", "Kaffrine", "Saint-Louis",
            "Bakel", "Kolda", "Sédhiou"]


def niveau_alerte(eau):
    """Seuils de démonstration, à valider avec le membre 1."""
    if eau >= 50:
        return "eleve"
    if eau >= 20:
        return "moyen"
    return "faible"


def situation(commune):
    """Indique quelle pluie fictive donner à une commune."""
    if commune in FORTES:
        return "forte"
    if commune in MOYENNES:
        return "moyenne"
    return "calme"


def generer_mesures():
    """Construit la liste de toutes les mesures."""
    mesures = []
    debut = datetime(2026, 8, 20, 12, 0)              # date d'exemple
    for region, commune, lat, lon, source_zone in COMMUNES:
        pluies = {"normal": [0, 1, 0, 2],
                  "montee": MONTEES[situation(commune)],
                  "decrue": [2, 0, 0, 0]}
        eau = 10                                      # niveau de départ (cm)
        for numero, scenario in enumerate(["normal", "montee", "decrue"]):
            if scenario != "decrue":                  # la décrue suit la montée
                eau = 10
            for i, pluie in enumerate(pluies[scenario]):
                eau = max(eau + pluie * 1.5 - 3, 0)   # formule de démonstration
                # montée puis décrue se suivent dans le temps
                heure = debut + timedelta(hours=numero * 4 + i)
                mesures.append({
                    "region": region,
                    "commune": commune,
                    "latitude": lat,
                    "longitude": lon,
                    "scenario": scenario,
                    "timestamp": heure.isoformat(),
                    "precipitation_mm": pluie,
                    "water_level_cm": round(eau),
                    "alerte": niveau_alerte(round(eau)),
                    "source": "simulated",            # donnée fictive
                    "source_zone": source_zone,       # pourquoi cette commune
                })
    return mesures


def generer_signalements(mesures):
    """Invente un message d'habitant par commune, au pic de la montée."""
    textes = {
        "faible": "Quelques flaques, on circule normalement.",
        "moyen": "L'eau monte dans la rue, le passage devient difficile.",
        "eleve": "La rue est inondée, l'eau arrive aux genoux.",
    }
    pics = [m for m in mesures if m["scenario"] == "montee"][3::4]
    signalements = []
    for numero, m in enumerate(pics, start=1):
        signalements.append({
            "report_id": f"R{numero:03d}",
            "commune": m["commune"],
            "timestamp": m["timestamp"],
            "description": textes[m["alerte"]],
            "status": "non verifie",
            "source": "simulated",
        })
    # un signalement qui CONTREDIT le capteur, pour tester l'agent
    calme = next(m for m in pics if m["alerte"] == "faible")
    signalements.append({
        "report_id": f"R{len(pics) + 1:03d}",
        "commune": calme["commune"],
        "timestamp": calme["timestamp"],
        "description": textes["eleve"],
        "status": "non verifie",
        "source": "simulated",
    })
    return signalements


def main():
    commune = "Keur Massar"                           # commune par défaut
    if "--commune" in sys.argv:
        commune = sys.argv[sys.argv.index("--commune") + 1]

    mesures = generer_mesures()
    signalements = generer_signalements(mesures)
    dataset = {
        "avertissement": "Toutes les mesures et tous les signalements sont fictifs.",
        "sources_zones": SOURCES,
        "mesures": mesures,
        "signalements": signalements,
    }
    with open("dataset.json", "w", encoding="utf-8") as fichier:
        json.dump(dataset, fichier, ensure_ascii=False, indent=2)
    print(len(mesures), "mesures et", len(signalements),
          "signalements enregistrés dans dataset.json")

    print(f"\n--- En direct : {commune}, montée des eaux (fictif) ---")
    for m in mesures:
        if m["commune"] == commune and m["scenario"] == "montee":
            print(m["timestamp"][11:16], "| pluie :", m["precipitation_mm"],
                  "mm | eau :", m["water_level_cm"], "cm | alerte :", m["alerte"])
            time.sleep(2)                             # effet « temps réel »


if __name__ == "__main__":
    main()
