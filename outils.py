
"""
Les OUTILS de l'agent IA SUNU ALERT.

Un outil permet à l'agent d'effectuer une action :
- consulter l'heure à Dakar ;
- rechercher une information sur Wikipédia ;
- chercher dans les documents ;
- consulter les données d'inondation fournies par l'API SUNU ALERT.
"""
import os
from dotenv import load_dotenv
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import requests
load_dotenv()


# ---------------------------------------------------------
# OUTIL 1 : HEURE DE DAKAR
# ---------------------------------------------------------

from evaluer_zone import evaluer_zone, charger_mesures, chercher_zone
def heure_dakar():
    """Renvoie la date et l'heure actuelles à Dakar."""

    jours = [
        "lundi", "mardi", "mercredi", "jeudi",
        "vendredi", "samedi", "dimanche"
    ]

    t = datetime.now(timezone.utc)

    return f"{jours[t.weekday()]} {t:%d/%m/%Y}, {t:%H:%M}"


# ---------------------------------------------------------
# OUTIL 2 : RECHERCHE WIKIPEDIA
# ---------------------------------------------------------

def wikipedia(sujet):
    """Cherche un résumé sur Wikipédia en français."""

    try:
        url = (
            "https://fr.wikipedia.org/api/rest_v1/page/summary/"
            + quote(sujet.replace(" ", "_"), safe="")
        )

        r = requests.get(
            url,
            headers={"User-Agent": "hackathon-isi-agent/1.0"},
            timeout=10
        )

        if r.status_code != 200:
            return f"Pas de page Wikipédia pour « {sujet} »."

        return r.json().get("extract", "Résumé vide.")

    except requests.RequestException:
        return "Impossible de contacter Wikipédia pour le moment."


# ---------------------------------------------------------
# OUTIL 3 : RECHERCHE DANS LES DOCUMENTS
# ---------------------------------------------------------

def chercher_dans_documents(mots):
    """
    Cherche des mots dans les fichiers .txt et .md
    du dossier documents/.
    """

    mots_cles = [
        m.lower()
        for m in mots.split()
        if len(m) > 2
    ]

    trouves = []

    dossier = Path(__file__).parent / "documents"

    if not dossier.exists():
        return "Le dossier documents/ n'existe pas."

    for f in dossier.glob("*.*"):

        if f.suffix not in (".txt", ".md"):
            continue

        for paragraphe in f.read_text(
            encoding="utf-8"
        ).split("\n\n"):

            score = sum(
                paragraphe.lower().count(m)
                for m in mots_cles
            )

            if score:
                trouves.append(
                    (score, f.name, paragraphe.strip())
                )

    trouves.sort(reverse=True)

    return "\n---\n".join(
        f"[{nom}] {texte}"
        for _, nom, texte in trouves[:3]
    ) or "Rien trouvé dans les documents."

def evaluer_risque_inondation(zone, scenario=""):
    """Consulte le risque actuel ou évalue un scénario simulé."""

    scenario = (scenario or "").strip()

    if scenario:
        return evaluer_zone(zone, scenario=scenario)

    try:
        mesures = charger_mesures()
    except (OSError, ValueError):
        return "Impossible de charger le dataset."

    zones = chercher_zone(zone, mesures)

    if not zones:
        return f"Aucune zone trouvée pour {zone}."

    if len(zones) > 1:
        liste = ", ".join(sorted(set(zones.values())))
        return f"Plusieurs zones correspondent : {liste}. Précisez le quartier."

    zone_id = next(iter(zones))

    return consulter_donnees_inondation(zone_id)

# ---------------------------------------------------------
# OUTIL 4 : CONSULTATION DE L'API SUNU ALERT
# ---------------------------------------------------------

def consulter_donnees_inondation(zone_id):
    """
    Consulte les données d'une zone auprès de l'API SUNU ALERT.

    L'API fournit notamment :
    - les mesures des capteurs ;
    - les signalements ;
    - l'âge de la dernière mesure ;
    - l'état de fraîcheur des données.
    """

    api_url = os.getenv(
    "API_BASE_URL", "http://127.0.0.1:8000"
).rstrip("/")

    try:
        url = f"{api_url}/agent-input/{quote(zone_id, safe='')}"

        reponse = requests.get(
            url,
            timeout=10
        )

        reponse.raise_for_status()

        donnees = reponse.json()

        return (
            f"Données SUNU ALERT pour la zone {zone_id} :\n"
            f"{__import__('json').dumps(donnees, ensure_ascii=False, indent=2)}"
        )

    except requests.exceptions.Timeout:
        return (
            "L'API SUNU ALERT met trop de temps à répondre. "
            "Veuillez réessayer."
        )

    except requests.exceptions.ConnectionError:
        return (
            "Impossible de contacter l'API SUNU ALERT. "
            "Vérifiez que le serveur FastAPI est démarré."
        )

    except requests.exceptions.HTTPError as e:
        return f"Erreur HTTP lors de la consultation de l'API : {e}"

    except requests.exceptions.RequestException as e:
        return f"Erreur de communication avec SUNU ALERT : {e}"

    except ValueError:
        return "L'API a renvoyé une réponse JSON invalide."


# ---------------------------------------------------------
# DESCRIPTIONS DES OUTILS
# Le modèle utilise ces descriptions pour choisir un outil.
# ---------------------------------------------------------

DESCRIPTIONS = [

    {
        "type": "function",
        "function": {
            "name": "heure_dakar",
            "description": "Donne la date et l'heure actuelles à Dakar.",
            "parameters": {
                "type": "object",
                "properties": {}
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "wikipedia",
            "description": "Recherche un résumé Wikipédia en français sur un sujet, une personne ou un lieu.",
            "parameters": {
                "type": "object",
                "properties": {
                    "sujet": {
                        "type": "string",
                        "description": "Le sujet à rechercher, par exemple Dakar."
                    }
                },
                "required": ["sujet"]
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "chercher_dans_documents",
            "description": "Cherche des informations dans les documents de l'école : règlement, FAQ ou cours.",
            "parameters": {
                "type": "object",
                "properties": {
                    "mots": {
                        "type": "string",
                        "description": "Les mots ou expressions à rechercher."
                    }
                },
                "required": ["mots"]
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "consulter_donnees_inondation",
            "description": (
                "Consulte l'API SUNU ALERT pour obtenir les mesures des capteurs, "
                "les signalements et la fraîcheur des données d'une zone exposée "
                "aux inondations. Utilise cet outil lorsqu'un utilisateur demande "
                "des informations sur le niveau d'eau, les mesures ou les "
                "signalements d'une zone."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "zone_id": {
                        "type": "string",
                        "description": (
                            "Identifiant exact de la zone à consulter, "
                            "par exemple ZONE_TEST_A."
                        )
                    }
                },
                "required": ["zone_id"]
                          }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "evaluer_risque_inondation",
            "description": (
                "Évalue le risque d'inondation du quartier demandé. "
                "Sans scénario, consulte les dernières mesures disponibles via l'API. "
                "Avec un scénario explicite, utilise le dataset de simulation. "
                "Respecte toujours le quartier demandé par l'utilisateur."
        ),
            "parameters": {
                "type": "object",
                "properties": {
                    "zone": {"type": "string"},
                    "scenario": {"type": "string"}
                },
                "required": ["zone"]
            }
        }
    }
]



# ---------------------------------------------------------
# REGISTRE DES FONCTIONS
# L'agent utilise ce dictionnaire pour exécuter les outils.
# ---------------------------------------------------------

FONCTIONS = {
    "heure_dakar": heure_dakar,
    "wikipedia": wikipedia,
    "chercher_dans_documents": chercher_dans_documents,
    "consulter_donnees_inondation": consulter_donnees_inondation,
    "evaluer_risque_inondation": evaluer_risque_inondation
}
