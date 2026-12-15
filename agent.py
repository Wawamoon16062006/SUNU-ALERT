
"""
Agent IA SUNU ALERT · Hackathon Agents IA ISI 2026

Un agent IA est composé de :
- un modèle : son cerveau ;
- des instructions : son rôle ;
- des outils : les actions qu'il peut effectuer ;
- une mémoire : l'historique de la conversation.

Cet agent peut notamment consulter les données de l'API SUNU ALERT.
"""

import json
import os

from dotenv import load_dotenv
from openai import OpenAI

import outils


# ---------------------------------------------------------
# 1. CONFIGURATION DU FOURNISSEUR IA
# ---------------------------------------------------------

load_dotenv()

FOURNISSEUR = os.getenv("FOURNISSEUR", "groq")

if FOURNISSEUR == "ollama":

    client = OpenAI(
        base_url="http://localhost:11434/v1",
        api_key="ollama"
    )

    MODELE = os.getenv("MODELE", "qwen2.5:3b")

else:

    cle_api = os.getenv("GROQ_API_KEY")

    if not cle_api:
        raise ValueError(
            "Clé GROQ_API_KEY introuvable. "
            "Vérifiez votre fichier .env."
        )

    client = OpenAI(
        base_url="https://api.groq.com/openai/v1",
        api_key=cle_api
    )

    MODELE = os.getenv("MODELE", "openai/gpt-oss-20b")


# ---------------------------------------------------------
# 2. INSTRUCTIONS DE L'AGENT
# ---------------------------------------------------------

INSTRUCTIONS = """
Tu es SUNU ALERT, un assistant intelligent de surveillance
et d'information sur les risques d'inondation.

Ton objectif est d'aider les utilisateurs à comprendre
les informations disponibles sur les zones surveillées.

Tu réponds toujours en français, de manière claire,
simple et concise.

UTILISATION DES OUTILS :

1. Lorsque l'utilisateur demande des informations sur une zone,
ses mesures de niveau d'eau ou ses signalements,
utilise obligatoirement l'outil consulter_donnees_inondation.

2. Transmets à cet outil l'identifiant exact de la zone.

3. Base tes réponses sur les données réellement retournées
par l'API SUNU ALERT.

4. N'invente jamais de mesures, de signalements,
de données météorologiques ou de niveaux de risque.

5. Si les données sont absentes, anciennes ou indisponibles,
indique-le clairement.

6. Précise toujours lorsque les mesures sont simulées.
Ne présente jamais une donnée simulée comme une mesure réelle.

7. Si l'utilisateur ne précise pas la zone,
demande-lui son identifiant de zone.

SÉCURITÉ :

Ne prétends jamais qu'une alerte réelle a été envoyée.
Ne prétends jamais qu'une zone est sûre sans données suffisantes.
Ne transforme pas une mesure isolée en prédiction certaine
d'une inondation.

Tu peux également utiliser tes autres outils pour obtenir
l'heure, consulter Wikipédia ou rechercher dans les documents.
"""


# ---------------------------------------------------------
# 3. FONCTION PRINCIPALE DE L'AGENT
# ---------------------------------------------------------

def repondre(question, historique=None, max_etapes=5):
    """
    Fait réfléchir l'agent.

    Étapes :
    1. Reçoit la question.
    2. Consulte le modèle IA.
    3. Détermine si un outil est nécessaire.
    4. Exécute l'outil demandé.
    5. Transmet le résultat au modèle.
    6. Renvoie la réponse finale.

    Renvoie :
        (réponse, liste des outils utilisés)
    """

    messages = [
        {
            "role": "system",
            "content": INSTRUCTIONS
        }
    ]

    messages += historique or []

    messages.append({
        "role": "user",
        "content": question
    })

    utilises = []

    for _ in range(max_etapes):

        try:

            # Le modèle analyse la question
            # et décide s'il doit utiliser un outil.

            r = client.chat.completions.create(
                model=MODELE,
                messages=messages,
                tools=outils.DESCRIPTIONS
            )

        except Exception as e:

            return (
                f"Désolé, le modèle ne répond pas "
                f"({type(e).__name__}). "
                "Vérifiez votre clé API et votre connexion.",
                utilises
            )

        msg = r.choices[0].message

        # -------------------------------------------------
        # 4. SI AUCUN OUTIL N'EST NÉCESSAIRE
        # -------------------------------------------------

        if not msg.tool_calls:

            return msg.content or "Je n'ai pas pu générer de réponse.", utilises

        # -------------------------------------------------
        # 5. SI LE MODÈLE DEMANDE UN OUTIL
        # -------------------------------------------------

        messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [
                {
                    "id": t.id,
                    "type": "function",
                    "function": {
                        "name": t.function.name,
                        "arguments": t.function.arguments
                    }
                }
                for t in msg.tool_calls
            ]
        })

        # -------------------------------------------------
        # 6. EXÉCUTION DES OUTILS
        # -------------------------------------------------

        for appel in msg.tool_calls:

            nom = appel.function.name

            try:

                # Récupération des paramètres transmis
                # par le modèle IA.

                args = json.loads(
                    appel.function.arguments or "{}"
                )

                # Vérification de l'existence de l'outil.

                if nom not in outils.FONCTIONS:
                    raise ValueError(
                        f"Outil inconnu : {nom}"
                    )

                # Exécution de la fonction Python.

                resultat = outils.FONCTIONS[nom](**args)

            except Exception as e:

                resultat = (
                    f"Erreur lors de l'exécution de l'outil "
                    f"{nom} : {type(e).__name__} - {e}"
                )

            utilises.append(nom)

            # Le résultat est transmis au modèle IA
            # pour qu'il puisse formuler sa réponse.

            messages.append({
                "role": "tool",
                "tool_call_id": appel.id,
                "content": str(resultat)[:4000]
            })

    return (
        "Je n'ai pas réussi à terminer ma réponse. "
        "Veuillez reformuler votre question.",
        utilises
    )


# ---------------------------------------------------------
# 7. LANCEMENT DE L'AGENT DANS LE TERMINAL
# ---------------------------------------------------------

if __name__ == "__main__":

    print("\n======================================")
    print("       SUNU ALERT - AGENT IA")
    print("======================================")

    print(f"Fournisseur : {FOURNISSEUR}")
    print(f"Modèle      : {MODELE}")

    print("\nAgent prêt !")
    print("Tapez 'quitter' pour arrêter.\n")

    historique = []

    while True:

        question = input("\nVous : ").strip()

        if question.lower() in ("quitter", "exit", ""):
            print("\nArrêt de SUNU ALERT. À bientôt !")
            break

        reponse, outils_utilises = repondre(
            question,
            historique
        )

        print(f"\nSUNU ALERT : {reponse}")

        if outils_utilises:

            print(
                "\nOutils utilisés : "
                + ", ".join(outils_utilises)
            )

        # Conservation de la conversation.

        historique += [
            {
                "role": "user",
                "content": question
            },
            {
                "role": "assistant",
                "content": reponse
            }
        ]
