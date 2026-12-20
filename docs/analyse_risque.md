# Analyse et évaluation du risque d'inondation

Documentation du module d'analyse de SUNU ALERT (Awa Diawara, Data Science).

> Toutes les données utilisées sont **simulées**. Les seuils sont des hypothèses de départ, à valider avec des données réelles.

## 1. Rôle du module

Le module analyse les données sur l'eau et la pluie d'une zone et fournit un **niveau de vigilance** (Faible, Moyen ou Elevé) accompagné d'une **justification** lisible. L'agent IA s'en sert comme outil pour répondre aux questions sur le risque d'un quartier.

| Fichier | Rôle |
|---|---|
| `flood_risk.py` | Contient la fonction `assess_risk()` : la logique d'évaluation du risque |
| `evaluer_zone.py` | Relie le dataset à `assess_risk()` : cherche un quartier et évalue sa mesure |
| `test_dataset.py` | Compare `assess_risk()` aux niveaux attendus du dataset |
| `outils.py` | Expose l'outil `evaluer_risque_inondation` à l'agent |

## 2. La fonction `assess_risk()`

```python
assess_risk(water_level_cm, alerte_level_cm, precipitation_mm=0)
```

**Entrées**

| Paramètre | Sens | Unité |
|---|---|---|
| `water_level_cm` | Niveau d'eau actuel | cm |
| `alerte_level_cm` | Seuil d'alerte de la zone | cm |
| `precipitation_mm` | Pluie cumulée sur 24 h (0 par défaut) | mm |

**Sortie** : un couple `(niveau, justification)`.

- `niveau` vaut `"Faible"`, `"Moyen"` ou `"Elevé"`.
- `justification` est une phrase, par exemple :
  `Niveau d'eau : 30% du seuil d'alerte (Faible), Pluie : 95 mm en 24h (Elevé).`

**Exemple**

```python
from flood_risk import assess_risk

niveau, justification = assess_risk(30, 100, 95)
# niveau = "Elevé"
```

## 3. Critères d'évaluation

La fonction note séparément l'eau et la pluie (0 = faible, 1 = moyen, 2 = élevé).

| Critère | Moyen | Élevé |
|---|---|---|
| Niveau d'eau / seuil d'alerte | ≥ 75 % | ≥ 100 % |
| Pluie cumulée sur 24 h | ≥ 50 mm | ≥ 80 mm |

Sous ces valeurs, la note est « Faible ».

### Règle de décision : le plus grave l'emporte

Le niveau final est la **note la plus haute** des deux critères (`max`). Un seul indicateur grave suffit à déclencher l'alerte : c'est le principe de précaution.

| Eau | Pluie | Résultat |
|---|---|---|
| Faible | Faible | Faible |
| Faible | Elevé | Elevé |
| Elevé | Faible | Elevé |
| Moyen | Moyen | Moyen |

Exemple : une pluie extrême (95 mm) avec une eau encore basse (30 % du seuil) donne **Elevé**, car l'eau va monter.

## 4. Vérification des données

Avant tout calcul, la fonction refuse les valeurs impossibles en levant une `ValueError` avec un message clair :

| Cas | Message |
|---|---|
| Seuil d'alerte ≤ 0 | « Le niveau d'alerte doit être supérieur à 0 cm. » |
| Niveau d'eau négatif | « Le niveau d'eau ne peut pas être négatif. » |
| Pluie négative | « La précipitation ne peut pas être négative. » |

Un seuil de 0 provoquerait sinon une division par zéro, et un résultat faux est plus dangereux qu'une erreur signalée.

## 5. Lien avec le dataset : `evaluer_zone()`

```python
evaluer_zone(nom_zone, scenario=None)
```

1. Cherche le quartier dans le dataset (sans tenir compte des accents ni des majuscules).
2. Prend sa mesure la plus récente, ou celle du `scenario` demandé.
3. Appelle `assess_risk()` avec le niveau d'eau, le seuil et la pluie de cette mesure.
4. Renvoie un texte avec la zone, l'heure de la mesure, le niveau et la justification.

Si le nom est inconnu, la fonction l'indique. S'il est ambigu (par exemple « Keur Massar »), elle propose la liste des quartiers possibles.

Le paramètre `scenario` accepte : `zone_calme`, `eau_proche_seuil`, `pluie_moyenne`, `pluie_extreme`, `seuil_depasse`. Il est utile pour la démonstration, car dans le dataset tous les scénarios d'une zone utilisent les mêmes heures (12h à 15h).

## 6. Intégration dans l'agent

L'outil `evaluer_risque_inondation(zone, scenario="")` est décrit dans `DESCRIPTIONS` et enregistré dans `FONCTIONS` (`outils.py`). `agent.py` le complète :

- **sans scénario** (cas normal), l'agent appelle `analyser_situation()`. Elle prend la **dernière mesure reçue par l'API** et, si l'API n'a rien reçu, un scénario **simulé** du dataset (« eau proche du seuil »). Dans les deux cas, le niveau vient de `assess_risk()` ;
- **avec un scénario** demandé explicitement, il appelle `evaluer_zone()`.

Les demandes de risque sont aussi traitées par l'agent **sans passer par le modèle de langage** : le niveau et la justification viennent toujours de `assess_risk()`, le modèle n'invente rien.

Exemple de question : « Quel est le risque d'inondation à Jaxaay 1 ? »

## 7. Tests

**Scénarios dans `flood_risk.py`** (lancer `python flood_risk.py`)

| Scénario | Eau (cm) | Seuil (cm) | Pluie (mm) | Attendu |
|---|---|---|---|---|
| Zone calme | 30 | 100 | 0 | Faible |
| Eau proche du seuil | 80 | 100 | 0 | Moyen |
| Pluie moyenne | 30 | 100 | 60 | Moyen |
| Pluie extrême | 30 | 100 | 95 | Elevé |
| Seuil dépassé | 130 | 100 | 0 | Elevé |

Un test vérifie aussi que la fonction refuse un seuil de 0.

**Test sur le dataset** (lancer `python test_dataset.py`)

Le dataset contient 1280 mesures (64 zones) et 65 signalements. Parmi les mesures, 320 portent un niveau attendu (64 Faible, 128 Moyen, 128 Elevé) : la fonction donne le même niveau sur **320 / 320** d'entre elles. Les 960 autres mesures n'ont pas de niveau attendu et sont ignorées.

## 8. Limites et pistes d'amélioration

- Les données sont simulées. Les seuils (75 %, 100 %, 50 mm, 80 mm) sont des hypothèses et doivent être validés avec des données réelles (par exemple celles de l'ANACIM).
- Le seuil d'alerte vaut 100 cm pour toutes les zones du dataset.
- Les signalements des habitants ne sont pas pris en compte dans l'évaluation : ils sont seulement enregistrés et affichés comme « non vérifiés ».
- La **vitesse de montée de l'eau** n'est pas utilisée. Elle pourrait servir de troisième critère, en comparant deux mesures successives d'une même zone.
- Les 5 scénarios d'une même zone partagent les mêmes heures : il n'existe donc pas de « mesure la plus récente » unique sans préciser le scénario.
