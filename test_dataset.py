"""
Teste assess_risk() sur le dataset du Membre 2.

Pour chaque mesure qui a un "niveau_attendu", on compare la réponse de
notre fonction avec ce niveau attendu. Les mesures sans niveau attendu
(null) sont ignorées.
"""

import json
from collections import Counter

from flood_risk import assess_risk


def tester_dataset(chemin):
    with open(chemin, encoding="utf-8") as f:
        donnees = json.load(f)

    total = 0
    corrects = 0
    ignorees = 0
    erreurs_par_scenario = Counter()

    for m in donnees["mesures"]:
        attendu = m["niveau_attendu"]
        if attendu is None:      # pas de réponse attendue pour cette mesure
            ignorees += 1
            continue

        niveau, justification = assess_risk(
            m["water_level_cm"], m["alerte_level_cm"], m["precipitation_mm"]
        )

        total += 1
        if niveau == attendu:
            corrects += 1
        else:
            erreurs_par_scenario[m["scenario"]] += 1
            print(f"ERREUR {m['zone_id']} {m['timestamp']} ({m['scenario']}) : "
                  f"eau {m['water_level_cm']} cm / seuil {m['alerte_level_cm']} cm, "
                  f"pluie {m['precipitation_mm']} mm "
                  f"→ moi : {niveau} | attendu : {attendu}")

    print(f"\n{corrects} / {total} mesures identiques au niveau attendu "
          f"({ignorees} mesures sans niveau attendu ignorées).")
    if erreurs_par_scenario:
        print("Erreurs par scénario :", dict(erreurs_par_scenario))


if __name__ == "__main__":
    tester_dataset("dataset.json")