"""Fonction à appeler par l'agent : classer_urgence(message)."""
import re
import unicodedata
from pathlib import Path

import joblib

_modele = None
ORDRE = ["information", "risque", "danger_immediat"]
# Filet de sécurité (textes sans accents). Ces mots ne peuvent que MONTER le niveau.
DANGER = r"au secours|wallu|noie|noyer|noyade|bloque|coince|electrocu|emporte|yobbu|effondr|ecroul|mabb|noyyiwul|ne (peut|peuvent) (pas|plus) (marcher|bouger|sortir|fuir)|menul (dox|yengu|genn|jog|daw)|menunu (genn|daw)"
RISQUE = r"electri|courant|enfant|xale|bebe|liir|inond|deborde|walangaan"


def _simplifier(texte):
    texte = unicodedata.normalize("NFD", texte.lower())           # sépare lettres et accents
    return "".join(c for c in texte if not unicodedata.combining(c))


def classer_urgence(message):
    global _modele
    if not message or not message.strip():
        raise ValueError("Message vide")
    if _modele is None:
        _modele = joblib.load(Path(__file__).resolve().parent / "modele_urgence.joblib")
    classe = str(_modele.predict([message])[0])                   # avis du modèle
    source = "classifieur_v1"
    texte = _simplifier(message)
    for motif, minimum in ((DANGER, "danger_immediat"), (RISQUE, "risque")):
        if re.search(motif, texte) and ORDRE.index(classe) < ORDRE.index(minimum):
            classe, source = minimum, "regle_mots_cles"
    return {"classe_urgence": classe, "danger_humain": classe == "danger_immediat", "source": source}
