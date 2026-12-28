"""
Les OUTILS de l'agent IA SUNU ALERT.

Un outil permet à l'agent d'effectuer une action :
- consulter l'heure à Dakar ;
- rechercher une information sur Wikipédia ;
- chercher dans les documents ;
- consulter les données d'inondation fournies par l'API SUNU ALERT.
"""
import os
import json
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

    if not isinstance(sujet, str) or not sujet.strip():
        return "Précisez un sujet Wikipédia."
    sujet = sujet.strip()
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

        if r.status_code == 404:
            return f"Pas de page Wikipédia pour « {sujet} »."

        r.raise_for_status()
        data = r.json()
        return data.get("extract", "Résumé vide.") if isinstance(data, dict) else "Réponse Wikipédia invalide."

    except (requests.RequestException, ValueError):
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

    if not mots_cles:
        return "Précisez des mots-clés de recherche."
    base = Path(__file__).parent
    fichiers = {f for dossier in (base / "documents", base / "docs")
                for f in dossier.rglob("*") if f.is_file() and f.suffix.lower() in (".txt", ".md")}
    fichiers.update(f for f in base.glob("reglement*.md") if f.is_file())
    if not fichiers:
        return "Aucun document texte disponible dans documents/, docs/ ou le règlement à la racine."
    for f in sorted(fichiers):
        try:
            contenu = f.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError):
            continue
        for paragraphe in contenu.split("\n\n"):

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

    if not isinstance(zone, str) or not zone.strip():
        return "Précisez un quartier couvert par SUNU ALERT."
    zone = zone.strip()
    scenario = (scenario or "").strip()

    if scenario:
        return evaluer_zone(zone, scenario=scenario)

    try:
        mesures = charger_mesures()
    except (OSError, ValueError):
        return "Impossible de charger le dataset."

    zones = chercher_zone(zone, mesures)
    from evaluer_zone import _simplifier
    noms = {_simplifier(zone)}
    zones = {z: q for z, q in zones.items() if any(m["zone_id"] == z and any(_simplifier(m[k]) in noms for k in ("zone_id", "quartier", "commune")) for m in mesures)}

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

    if not isinstance(zone_id, str) or not zone_id.strip():
        return "Identifiant de zone manquant."
    zone_id = zone_id.strip()
    api_url = os.getenv(
    "API_BASE_URL", "http://127.0.0.1:8001"
).rstrip("/")

    try:
        url = f"{api_url}/agent-input/{quote(zone_id, safe='')}"

        reponse = requests.get(
            url,
            timeout=10
        )

        reponse.raise_for_status()

        donnees = reponse.json()
        if not isinstance(donnees, dict) or donnees.get("zone_id") != zone_id:
            return "Réponse API invalide ou zone incohérente."
        mesures = donnees.get("measurements")
        if not isinstance(mesures, list):
            return "Réponse API invalide : mesures manquantes."
        if not mesures:
            etat = "Aucune mesure actuelle disponible."
        elif donnees.get("data_fresh") is not True:
            etat = "Mesures anciennes ou fraîcheur inconnue : ne pas les présenter comme actuelles."
        else:
            etat = "Mesures récentes selon l’API."
        return (
            f"Données SUNU ALERT pour la zone {zone_id} :\n"
            f"{etat}\nProjet de simulation : aucune alerte officielle.\n"
            f"{json.dumps(donnees, ensure_ascii=False, indent=2)}"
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

# ---------------------------------------------------------
# LOCALISATION ET METEO (via l'API SUNU)
# ---------------------------------------------------------

API_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8001").rstrip("/")


def _appeler_api(chemin, parametres):
    try:
        r = requests.get(f"{API_URL}{chemin}", params=parametres, timeout=15)
        if r.status_code != 200:
            return f"Erreur {r.status_code} : {r.json().get('detail', 'inconnue')}"
        return json.dumps(r.json(), ensure_ascii=False)
    except (requests.RequestException, ValueError):
        return "Impossible de contacter l'API SUNU ALERT."


def get_location(quartier):
    """Trouve les coordonnees GPS d'un quartier suivi."""
    return _appeler_api("/outils/location", {"quartier": quartier})


def get_meteo(latitude, longitude):
    """Pluie recente, humidite et prevision pour une position."""
    return _appeler_api(
        "/outils/meteo",
        {"latitude": latitude, "longitude": longitude}
    )


def get_meteo_quartier(quartier):
    """Meteo d'un quartier en une seule etape, en texte lisible."""
    brut = get_location(quartier)
    try:
        lieu = json.loads(brut)
    except ValueError:
        return brut
    brut = get_meteo(lieu["latitude"], lieu["longitude"])
    try:
        m = json.loads(brut)
    except ValueError:
        return brut

    def v(cle, unite):
        return "non disponible" if m[cle] is None else f"{m[cle]} {unite}"

    return (
        f"Météo à {lieu['quartier']} : pluie sur 24 h : {v('pluie_24h_mm', 'mm')}, "
        f"sur 72 h : {v('pluie_72h_mm', 'mm')}, humidité : {v('humidite_pct', '%')}, "
        f"pluie prévue sur 24 h : {v('prevision_pluie_24h_mm', 'mm')}. "
        "Source : Open-Meteo (estimation, pas un capteur)."
    )


DESCRIPTIONS.append({"type": "function", "function": {
    "name": "get_meteo_quartier",
    "description": "Météo d'un quartier : pluie récente, humidité et prévision (Open-Meteo).",
    "parameters": {"type": "object", "properties": {"quartier": {"type": "string"}}, "required": ["quartier"]}}})
FONCTIONS["get_meteo_quartier"] = get_meteo_quartier
