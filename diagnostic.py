"""Cherche pourquoi un signalement n'est pas transmis. N'affiche aucun secret."""
import os

import agent

telephone = os.getenv("SUNU_AGENT_TELEPHONE")
mot_de_passe = os.getenv("SUNU_AGENT_MOT_DE_PASSE")
print("API utilisee            :", agent.API)
print("Telephone dans .env     :", "oui" if telephone else "NON")
print("Mot de passe dans .env  :", "oui" if mot_de_passe else "NON")

_, erreur = agent.appel_api("GET", "/health")
print("API joignable           :", erreur or "oui")

if telephone and mot_de_passe:
    _, erreur = agent.appel_api("POST", "/connexion", corps={
        "telephone": telephone, "mot_de_passe": mot_de_passe})
    print("Connexion du compte     :", erreur or "oui")

en_attente = [r for r in agent._lire() if not r.get("envoye")]
print("Signalements en attente :", len(en_attente))
for zone in sorted({r["zone_id"] for r in en_attente}):
    mesures = agent.dataset().get(zone, {})
    nom = next(iter(mesures.values()))["quartier"] if mesures else zone
    _, erreur = agent.appel_api("GET", "/outils/location", quartier=nom)
    print(f"  quartier « {nom} » connu de la base :", erreur or "oui")
