""" SUNU ALERT  """
import json                                   # écrire le fichier JSON
import sys
import argparse
from pathlib import Path                                    # lire les options tapées
import time                                   # faire des pauses
from datetime import datetime, timedelta      # gérer les heures

# Sources qui justifient le choix des zones (presse et rapports)
SOURCES = {
    "RAPPORT_2020": "https://www.vie-publique.sn/docs/b8acabd3-6603-40df-8ce2-6aea9606b198/rapport-general-mission-information-parlementaire-inondations-senegal-octobre-2020.pdf",
    "RUFISQUE": "https://www.dakaractu.com/Fortes-pluies-sur-Dakar-Rufisque-renoue-avec-ses-vieilles-habitudes-_a252246.html",
    "THIES": "https://lequotidien.sn/apres-les-fortes-pluies-dhier-a-thies-plusieurs-quartiers-dans-les-eaux/",
    "MBOUR": "https://enqueteplus.com/content/gestion-des-inondations-mbour-se-pr%C3%A9pare-au-pire",
    "JOAL": "https://www.journaldusenegal.com/un-projet-dassainissement-de-61-milliards-a-joal-fadiouth/",
    "DIOURBEL_2025": "https://fr.allafrica.com/stories/202508230061.html",
    "TOUBA_FETO": "https://fr.allafrica.com/stories/202508250130.html",
    "TOUBA_QUARTIERS": "https://lesoleil.sn/actualites/societe-fait-divers/touba-sous-les-eaux-les-quartiers-sinistres-attendent-des-solutions/",
    "FATICK": "https://teranganews.sn/2022/09/fatick-apres-de-fortes-pluies-dorel-darou-rahmane-peulga-ndouck-darou-salam-et-escale-plusieurs-quartiers-pataugent/",
    "KAOLACK": "https://www.dakaractu.com/Fortes-pluies-a-Kaolack-Des-quartiers-sous-les-eaux-les-populations-desemparees_a263929.html",
    "KAFFRINE": "https://www.dakaractu.com/Inondations-Les-populations-de-Kaolack-et-Kaffrine-pataugent-Des-centaines-de-sinistres-enregistres-Des-affrontements_a175240.html",
    "KOUNGHEUL": "https://bambouckinfos.com/inondations-a-koungheul-pastef-se-mobilise-du-cote-des-sinistres/",
    "LOUGA": "https://www.leral.net/Louga-une-forte-pluie-cree-des-inondations-dans-plusieurs-quartiers_a5722.html",
    "SAINT_LOUIS_KHAR_YALLAH": "https://seneplus.com/node/207993",
    "SAINT_LOUIS_QUARTIERS": "https://www.ndarinfo.com/Inondations-a-Saint-Louis-le-quotidien-difficile-des-habitants-des-zones-vulnerables_a41408.html",
    "RICHARD_TOLL": "https://lesoleil.sn/actualites/environnement/quartier-guadalkhout-richard-toll-une-vie-rythmee-par-la-taouey/",
    "MATAM": "https://www.koldanews.com/2020/09/15/inondations-effondrement-de-batiments-matam-en-zone-rouge-a1248352.html",
    "OUROSSOGUI": "https://laviesenegalaise.com/inondations-a-matam-ourossogui-village-de-hodio-submerges-eaux/",
    "TAMBACOUNDA": "https://mha.gouv.sn/visite-du-ministre-de-lhydraulique-et-de-lassainissement-plusieurs-quartiers-suite-aux-fortes-pluies-du-16-juillet-de-tambacounda/",
    "BAKEL": "https://seneweb.com/fr/news/8/bakel-des-familles-de-bakel-coura-denoncent-labandon-apres-les-inondations_n_469629.html",
    "KEDOUGOU": "https://www.dakaractu.com/Kedougou-Inondation-Plusieurs-concessions-inondees-par-les-eaux-les-populations-indexent-la-CDE_a207290.html",
    "KOLDA": "https://www.dakaractu.com/Fortes-pluies-a-Kolda-Entre-inondations-destructions-de-rizieres_a253336.html",
    "SEDHIOU": "https://www.lactuacho.com/sedhiou-une-forte-pluie-fait-des-degats-a-diende-une-cinquantaine-de-maisons-endommagees/",
    "ZIGUINCHOR": "https://www.xibaaru.sn/inondations-a-ziguinchor-soumaila-manga-explique-pourquoi-le-mal-persiste/",
    "ZIGUINCHOR_GOUMEL": "https://www.seneweb.com/en/news/Societe/il-pleut-des-cordes-sur-ziguinchor-goumel-devaste_n_445894.html",
    "YOFF_2026": "https://lesoleil.sn/actualites/societe-fait-divers/inondations-a-yoff-le-maire-seydina-issa-laye-sambe-au-chevet-des-populations-impactees/",
    "GRAND_YOFF_2026": "https://www.senenews.com/actualites/fortes-pluies-a-grand-yoff-un-mort-quatre-blesses-et-dimportants-degats_601970.html",
}

# (région, commune, quartier, latitude, longitude, source)
# Chaque quartier est cité comme inondé dans la source indiquée.
# Les coordonnées sont celles de la COMMUNE (ou de la ville voisine), approximatives.
ZONES = [
    ("Dakar", "Yoff", "Ouest Foire", 14.74930, -17.47059, "YOFF_2026"),
    ("Dakar", "Grand Yoff", "Grand Yoff", 14.73670, -17.45280, "GRAND_YOFF_2026"),
    ("Dakar", "Yoff", "Nord Foire", 14.75284, -17.45945, "YOFF_2026"),
    ("Dakar", "Keur Massar", "Jaxaay 1", 14.78, -17.31, "RAPPORT_2020"),
    ("Dakar", "Keur Massar", "Tawfekh Yakaar", 14.78, -17.31, "RAPPORT_2020"),
    ("Dakar", "Pikine", "Thiaroye sur Mer", 14.75, -17.39, "RAPPORT_2020"),
    ("Dakar", "Pikine", "Yeumbeul Nord", 14.77, -17.33, "RAPPORT_2020"),
    ("Dakar", "Guédiawaye", "Wakhinane Nimzatt", 14.77, -17.40, "RAPPORT_2020"),
    ("Dakar", "Guédiawaye", "Médina Gounass", 14.77, -17.40, "RAPPORT_2020"),
    ("Dakar", "Rufisque", "Vieille ville", 14.72, -17.27, "RUFISQUE"),
    ("Thiès", "Thiès", "Médina Fall", 14.79, -16.93, "THIES"),
    ("Thiès", "Thiès", "Randoulène", 14.79, -16.93, "THIES"),
    ("Thiès", "Thiès", "Keur Issa", 14.79, -16.93, "THIES"),
    ("Thiès", "Mbour", "Escale", 14.42, -16.96, "MBOUR"),
    ("Thiès", "Mbour", "Gouye Mouride", 14.42, -16.96, "MBOUR"),
    ("Thiès", "Mbour", "Thiamassas", 14.42, -16.96, "MBOUR"),
    ("Thiès", "Joal-Fadiouth", "Santhie", 14.17, -16.84, "JOAL"),
    ("Thiès", "Joal-Fadiouth", "Tilène", 14.17, -16.84, "JOAL"),
    ("Thiès", "Joal-Fadiouth", "Ngolnack", 14.17, -16.84, "JOAL"),
    ("Diourbel", "Diourbel", "Paris 3", 14.66, -16.23, "DIOURBEL_2025"),
    ("Diourbel", "Diourbel", "Médinatoul", 14.66, -16.23, "DIOURBEL_2025"),
    ("Diourbel", "Diourbel", "Cité Basse", 14.66, -16.23, "DIOURBEL_2025"),
    ("Diourbel", "Touba", "Féto", 14.86, -15.88, "TOUBA_FETO"),
    ("Diourbel", "Touba", "Nguiranène", 14.86, -15.88, "TOUBA_QUARTIERS"),
    ("Diourbel", "Touba", "Keur Niang", 14.86, -15.88, "TOUBA_QUARTIERS"),
    ("Fatick", "Fatick", "Dorel", 14.34, -16.41, "FATICK"),
    ("Fatick", "Fatick", "Darou Rahmane", 14.34, -16.41, "FATICK"),
    ("Fatick", "Fatick", "Peulga", 14.34, -16.41, "FATICK"),
    ("Kaolack", "Kaolack", "Médina Mbaba", 14.15, -16.07, "KAOLACK"),
    ("Kaolack", "Kaolack", "Léona", 14.15, -16.07, "KAOLACK"),
    ("Kaolack", "Kaolack", "Ngane", 14.15, -16.07, "KAOLACK"),
    ("Kaffrine", "Kaffrine", "Diamaguène Centre", 14.11, -15.55, "KAFFRINE"),
    ("Kaffrine", "Koungheul", "Campement", 13.98, -14.80, "KOUNGHEUL"),
    ("Kaffrine", "Koungheul", "Bamba Modou Coura", 13.98, -14.80, "KOUNGHEUL"),
    ("Louga", "Louga", "Santhiaba Sud", 15.62, -16.22, "LOUGA"),
    ("Louga", "Louga", "Keur Serigne Louga", 15.62, -16.22, "LOUGA"),
    ("Louga", "Louga", "Montagne", 15.62, -16.22, "LOUGA"),
    ("Saint-Louis", "Saint-Louis", "Khar Yalla", 16.02, -16.49, "SAINT_LOUIS_KHAR_YALLAH"),
    ("Saint-Louis", "Saint-Louis", "Guinaw Rail", 16.02, -16.49, "SAINT_LOUIS_QUARTIERS"),
    ("Saint-Louis", "Saint-Louis", "Diaminar", 16.02, -16.49, "SAINT_LOUIS_QUARTIERS"),
    ("Saint-Louis", "Saint-Louis", "Médina Darou", 16.02, -16.49, "SAINT_LOUIS_QUARTIERS"),
    ("Saint-Louis", "Richard-Toll", "Guadalkhout", 16.46, -15.70, "RICHARD_TOLL"),
    ("Matam", "Matam", "Soubalo", 15.66, -13.26, "MATAM"),
    ("Matam", "Matam", "Gande", 15.66, -13.26, "MATAM"),
    ("Matam", "Matam", "Tiayde", 15.66, -13.26, "MATAM"),
    ("Matam", "Ourossogui", "Quartier moderne", 15.60, -13.32, "OUROSSOGUI"),
    ("Tambacounda", "Tambacounda", "Pont", 13.77, -13.67, "TAMBACOUNDA"),
    ("Tambacounda", "Tambacounda", "Abattoirs", 13.77, -13.67, "TAMBACOUNDA"),
    ("Tambacounda", "Tambacounda", "Médina Coura", 13.77, -13.67, "TAMBACOUNDA"),
    ("Tambacounda", "Tambacounda", "Dépôt", 13.77, -13.67, "TAMBACOUNDA"),
    ("Tambacounda", "Bakel", "Bakel Coura", 14.90, -12.46, "BAKEL"),
    ("Tambacounda", "Bakel", "Dar Salam", 14.90, -12.46, "BAKEL"),
    ("Kédougou", "Kédougou", "Gomba", 12.56, -12.17, "KEDOUGOU"),
    ("Kédougou", "Kédougou", "Dalaba", 12.56, -12.17, "KEDOUGOU"),
    ("Kédougou", "Kédougou", "Mosquée", 12.56, -12.17, "KEDOUGOU"),
    ("Kolda", "Kolda", "Saré Kémo", 12.89, -14.94, "KOLDA"),
    ("Kolda", "Kolda", "Sinthiang Tountouroung", 12.89, -14.94, "KOLDA"),
    ("Sédhiou", "Diendé", "Bloc garage", 12.71, -15.56, "SEDHIOU"),
    ("Sédhiou", "Diendé", "Aynou Salam", 12.71, -15.56, "SEDHIOU"),
    ("Sédhiou", "Diendé", "Diendé-ville", 12.71, -15.56, "SEDHIOU"),
    ("Ziguinchor", "Ziguinchor", "Goumel", 12.57, -16.27, "ZIGUINCHOR_GOUMEL"),
    ("Ziguinchor", "Ziguinchor", "Belfort", 12.57, -16.27, "ZIGUINCHOR"),
    ("Ziguinchor", "Ziguinchor", "Santhiaba", 12.57, -16.27, "ZIGUINCHOR"),
    ("Ziguinchor", "Ziguinchor", "Kandé", 12.57, -16.27, "ZIGUINCHOR"),
]

# Les 5 scénarios de test du membre 1 : (eau finale en cm, pluie finale, niveau attendu)
SCENARIOS = {
    "zone_calme":       (30, 0, "Faible"),
    "eau_proche_seuil": (80, 0, "Moyen"),
    "pluie_moyenne":    (30, 60, "Moyen"),
    "pluie_extreme":    (30, 95, "Elevé"),
    "seuil_depasse":    (130, 0, "Elevé"),
}

# Seuil d'alerte (cm), le même que dans les tests du membre 1
ALERTE_LEVEL_CM = 100

# Scénario montré en direct pour chaque zone : choix ARBITRAIRE pour la démo,
# ce n'est pas un classement de vulnérabilité. Les zones absentes = zone_calme.
ASSIGNATION = {
    # seuil dépassé
    "Jaxaay 1": "seuil_depasse", "Médina Gounass": "seuil_depasse",
    "Khar Yalla": "seuil_depasse", "Goumel": "seuil_depasse",
    "Bakel Coura": "seuil_depasse", "Keur Niang": "seuil_depasse",
    "Randoulène": "seuil_depasse", "Soubalo": "seuil_depasse",
    "Thiamassas": "seuil_depasse", "Dorel": "seuil_depasse",
    # pluie extrême
    "Thiaroye sur Mer": "pluie_extreme", "Paris 3": "pluie_extreme",
    "Médina Mbaba": "pluie_extreme", "Gomba": "pluie_extreme",
    "Saré Kémo": "pluie_extreme", "Gande": "pluie_extreme",
    "Belfort": "pluie_extreme", "Santhie": "pluie_extreme",
    "Abattoirs": "pluie_extreme",
    # eau proche du seuil
    "Tawfekh Yakaar": "eau_proche_seuil", "Wakhinane Nimzatt": "eau_proche_seuil",
    "Féto": "eau_proche_seuil", "Léona": "eau_proche_seuil",
    "Diamaguène Centre": "eau_proche_seuil", "Dalaba": "eau_proche_seuil",
    "Guinaw Rail": "eau_proche_seuil", "Pont": "eau_proche_seuil",
    "Santhiaba Sud": "eau_proche_seuil", "Quartier moderne": "eau_proche_seuil",
    "Campement": "eau_proche_seuil",
    # pluie moyenne
    "Yeumbeul Nord": "pluie_moyenne", "Vieille ville": "pluie_moyenne",
    "Médina Fall": "pluie_moyenne", "Cité Basse": "pluie_moyenne",
    "Diaminar": "pluie_moyenne", "Tiayde": "pluie_moyenne",
    "Sinthiang Tountouroung": "pluie_moyenne", "Mosquée": "pluie_moyenne",
    "Escale": "pluie_moyenne", "Darou Rahmane": "pluie_moyenne",
    "Guadalkhout": "pluie_moyenne", "Keur Serigne Louga": "pluie_moyenne",
    "Aynou Salam": "pluie_moyenne", "Médina Coura": "pluie_moyenne",
    "Kandé": "pluie_moyenne",
}


def nom_zone(quartier, commune):
    """Le nom d'une zone : le quartier s'il existe, sinon la commune."""
    return quartier if quartier else commune


def scenario_de(quartier, commune):
    """Scénario montré en direct pour cette zone."""
    return ASSIGNATION.get(nom_zone(quartier, commune), "zone_calme")


def generer_mesures():
    """Pour chaque zone et chaque scénario : 4 mesures qui montent vers les valeurs finales."""
    mesures = []
    debut = datetime(2026, 8, 20, 12, 0)              # date d'exemple
    for region, commune, quartier, lat, lon, source_zone in ZONES:
        for scenario, (eau_final, pluie_final, attendu) in SCENARIOS.items():
            for i in range(4):                        # 4 heures
                part = (i + 1) / 4                    # 25 %, 50 %, 75 %, 100 %
                mesures.append({
                    "zone_id": (region + "_" + nom_zone(quartier, commune)
                                ).upper().replace(" ", "_"),
                    "region": region,
                    "commune": commune,
                    "quartier": quartier,             # None = commune seule
                    "latitude": lat,                  # position de la commune
                    "longitude": lon,
                    "scenario": scenario,
                    "timestamp": (debut + timedelta(hours=i)).isoformat(),
                    "precipitation_mm": round(pluie_final * part),
                    "water_level_cm": round(10 + (eau_final - 10) * part),
                    "alerte_level_cm": ALERTE_LEVEL_CM,
                    # résultat attendu (tests du membre 1), seulement à la dernière mesure
                    "niveau_attendu": attendu if i == 3 else None,
                    "source": "simulated",            # donnée fictive
                    "source_zone": source_zone,       # pourquoi cette zone
                })
    return mesures


def generer_signalements(mesures):
    """Invente un message d'habitant par zone, selon son scénario en direct."""
    textes = {
        "Faible": "Quelques flaques, on circule normalement.",
        "Moyen": "L'eau monte dans la rue, le passage devient difficile.",
        "Elevé": "La rue est inondée, l'eau arrive aux genoux.",
    }
    # dernière mesure du scénario en direct de chaque zone
    pics = [m for m in mesures if m["niveau_attendu"]
            and m["scenario"] == scenario_de(m["quartier"], m["commune"])]
    signalements = []
    for numero, m in enumerate(pics, start=1):
        signalements.append({
            "report_id": f"R{numero:03d}",
            "zone_id": m["zone_id"],
            "commune": m["commune"],
            "quartier": m["quartier"],
            "timestamp": m["timestamp"],
            "description": textes[m["niveau_attendu"]],
            "status": "non verifie",
            "source": "simulated",
        })
    # un signalement qui CONTREDIT la mesure, pour tester l'agent
    calme = next(m for m in pics if m["niveau_attendu"] == "Faible")
    signalements.append({
        "report_id": f"R{len(pics) + 1:03d}",
        "zone_id": calme["zone_id"],
        "commune": calme["commune"],
        "quartier": calme["quartier"],
        "timestamp": calme["timestamp"],
        "description": textes["Elevé"],
        "status": "non verifie",
        "source": "simulated",
    })
    return signalements


def main():
    parser = argparse.ArgumentParser(description="Générateur du dataset simulé SUNU ALERT")
    parser.add_argument("--commune", choices=sorted({z[1] for z in ZONES}))
    commune = parser.parse_args().commune

    mesures = generer_mesures()
    signalements = generer_signalements(mesures)
    dataset = {
        "avertissement": "Toutes les mesures et tous les signalements sont fictifs. "
                         "Chaque quartier est cité dans la source indiquée, à vérifier.",
        "unites": {"water_level_cm": "cm", "alerte_level_cm": "cm",
                   "precipitation_mm": "mm cumulés sur 24 h"},
        "sources_zones": SOURCES,
        "mesures": mesures,
        "signalements": signalements,
    }
    with (Path(__file__).resolve().parent / "dataset.json").open("w", encoding="utf-8") as fichier:
        json.dump(dataset, fichier, ensure_ascii=False, indent=2)
    print(len(mesures), "mesures et", len(signalements),
          "signalements enregistrés dans dataset.json")

    direct = [m for m in mesures
              if m["scenario"] == scenario_de(m["quartier"], m["commune"])
              and (commune is None or m["commune"] == commune)]
    heures = sorted({m["timestamp"] for m in direct})
    print("\n--- Montée des eaux en direct ---")
    for heure in heures:                              # une heure après l'autre
        print("\n" + heure[11:16])
        for m in direct:
            if m["timestamp"] == heure:               # toutes les zones
                lieu = f"{m['commune']} / {m['quartier']}" if m["quartier"] else m["commune"]
                print(f"  {m['region']:<12} {lieu:<30} | pluie : "
                      f"{m['precipitation_mm']:>3} | eau : {m['water_level_cm']:>3} cm"
                      f" | seuil : {m['alerte_level_cm']}")
        time.sleep(2)                                 # effet « temps réel »


if __name__ == "__main__":
    main()
