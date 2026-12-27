"""Inscription, connexion et roles de SUNU ALERT."""

import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from mysql.connector import Error, IntegrityError
from pwdlib import PasswordHash
from pydantic import BaseModel, Field

from db_et_outils import connexion_mysql

router = APIRouter(tags=["Comptes"])
hacheur = PasswordHash.recommended()
jeton_http = HTTPBearer()

# Sans SECRET_KEY, les connexions expirent a chaque redemarrage de l'API.
SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)
DUREE_HEURES = 12


class Inscription(BaseModel):
    nom: str = Field(min_length=2, max_length=100)
    telephone: str = Field(pattern=r"^\+?[0-9]{9,15}$")
    mot_de_passe: str = Field(min_length=8, max_length=128)
    quartier_id: Optional[int] = None


class Connexion(BaseModel):
    telephone: str
    mot_de_passe: str


def requete_sql(requete: str, valeurs: tuple, ecriture: bool = False):
    connexion = None
    try:
        connexion = connexion_mysql()
        if connexion is None:
            raise HTTPException(503, "Base de donnees indisponible")
        curseur = connexion.cursor(dictionary=True)
        curseur.execute(requete, valeurs)
        if ecriture:
            connexion.commit()
            return curseur.lastrowid
        return curseur.fetchone()
    except IntegrityError as erreur:
        if erreur.errno == 1062:
            raise HTTPException(409, "Ce numero de telephone est deja inscrit")
        raise HTTPException(400, "Quartier inexistant")
    except Error as erreur:
        print(f"ERREUR MySQL : {erreur}")
        raise HTTPException(503, "Base de donnees indisponible")
    finally:
        if connexion is not None and connexion.is_connected():
            connexion.close()


@router.post("/inscription", status_code=201)
def inscription(data: Inscription):
    # Le role n'est jamais choisi par la personne qui s'inscrit.
    nouvel_id = requete_sql(
        "INSERT INTO utilisateurs "
        "(nom, telephone, mot_de_passe, role, quartier_id) "
        "VALUES (%s, %s, %s, 'utilisateur', %s)",
        (data.nom, data.telephone, hacheur.hash(data.mot_de_passe),
         data.quartier_id),
        ecriture=True
    )
    return {"status": "success", "utilisateur_id": nouvel_id}


@router.post("/connexion")
def connexion_utilisateur(data: Connexion):
    compte = requete_sql(
        "SELECT id, mot_de_passe, role FROM utilisateurs WHERE telephone = %s",
        (data.telephone,)
    )
    valide = False
    if compte:
        try:
            valide = hacheur.verify(data.mot_de_passe, compte["mot_de_passe"])
        except Exception:
            valide = False
    if not valide:
        raise HTTPException(401, "Telephone ou mot de passe incorrect")

    jeton = jwt.encode(
        {
            "sub": str(compte["id"]),
            "exp": datetime.now(timezone.utc) + timedelta(hours=DUREE_HEURES)
        },
        SECRET_KEY,
        algorithm="HS256"
    )
    return {"token": jeton, "role": compte["role"]}


def utilisateur_connecte(
    identifiants: HTTPAuthorizationCredentials = Depends(jeton_http)
):
    try:
        contenu = jwt.decode(
            identifiants.credentials, SECRET_KEY, algorithms=["HS256"]
        )
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Session invalide ou expiree")

    compte = requete_sql(
        "SELECT id, nom, telephone, role, quartier_id "
        "FROM utilisateurs WHERE id = %s",
        (int(contenu["sub"]),)
    )
    if not compte:
        raise HTTPException(401, "Compte introuvable")
    return compte


def administrateur(compte: dict = Depends(utilisateur_connecte)):
    """A ajouter aux routes reservees aux administrateurs."""
    if compte["role"] != "admin":
        raise HTTPException(403, "Reserve aux administrateurs")
    return compte


@router.get("/moi")
def moi(compte: dict = Depends(utilisateur_connecte)):
    return compte
