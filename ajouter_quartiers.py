"""Ajoute dans MySQL les quartiers du dataset qui manquent dans la base."""
import os
import unicodedata
from getpass import getpass

import agent
from db_et_outils import connexion_mysql


def cle(nom):
    texte = unicodedata.normalize("NFD", nom.casefold().replace("-", " "))
    return " ".join("".join(
        c for c in texte if unicodedata.category(c) != "Mn").split())


if not os.getenv("MYSQL_PASSWORD"):
    os.environ["MYSQL_PASSWORD"] = getpass("Mot de passe MySQL (invisible) : ")

connexion = connexion_mysql()
if connexion is None:
    raise SystemExit("Connexion MySQL impossible.")
curseur = connexion.cursor()
curseur.execute("SELECT nom FROM quartiers")
connus = {cle(nom) for (nom,) in curseur.fetchall()}

manquants = {}
for scenarios in agent.dataset().values():
    m = next(iter(scenarios.values()))
    if (m.get("quartier") and m.get("latitude") is not None
            and m.get("longitude") is not None
            and cle(m["quartier"]) not in connus):
        manquants[cle(m["quartier"])] = (
            m["quartier"], m["latitude"], m["longitude"])

if not manquants:
    raise SystemExit("Aucun quartier a ajouter.")

print(f"{len(manquants)} quartier(s) a ajouter :")
for nom, lat, lon in manquants.values():
    print(f"  - {nom} ({lat}, {lon})")

if input("Tapez oui pour les ajouter : ").strip().lower() == "oui":
    curseur.executemany(
        "INSERT INTO quartiers (nom, latitude, longitude) VALUES (%s, %s, %s)",
        list(manquants.values()))
    connexion.commit()
    print("Ajout termine.")
else:
    print("Rien n'a ete modifie.")
connexion.close()
