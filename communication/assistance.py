"""Demandes d'assistance et actions reservees aux administrateurs."""

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from mysql.connector import Error, IntegrityError

from communication.auth import administrateur, utilisateur_connecte
from db_et_outils import connexion_mysql

router = APIRouter()


class Demande(BaseModel):
    quartier_id: int
    description: str = Field(min_length=1, max_length=5000)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)


class StatutDemande(BaseModel):
    statut: Literal["en_cours", "traitee"]


class StatutSignalement(BaseModel):
    statut: Literal["en_attente", "valide", "rejete"]


def sql(requete: str, valeurs: tuple = (), mode: str = "lire"):
    connexion = None
    try:
        connexion = connexion_mysql()
        if connexion is None:
            raise HTTPException(503, "Base de donnees indisponible")
        curseur = connexion.cursor(dictionary=True)
        curseur.execute(requete, valeurs)
        if mode == "lire":
            return curseur.fetchall()
        connexion.commit()
        return curseur.lastrowid
    except IntegrityError:
        raise HTTPException(400, "Quartier inexistant")
    except Error as erreur:
        print(f"ERREUR MySQL : {erreur}")
        raise HTTPException(503, "Base de donnees indisponible")
    finally:
        if connexion is not None and connexion.is_connected():
            connexion.close()


def verifier_existe(table: str, identifiant: int):
    # table vient uniquement de ce fichier, jamais de l'utilisateur
    if not sql(f"SELECT id FROM {table} WHERE id = %s", (identifiant,)):
        raise HTTPException(404, "Element introuvable")


@router.post("/demandes-assistance", status_code=201, tags=["Assistance"])
def creer_demande(
    data: Demande,
    compte: dict = Depends(utilisateur_connecte)
):
    nouvel_id = sql(
        "INSERT INTO demandes_assistance "
        "(utilisateur_id, quartier_id, description, latitude, longitude) "
        "VALUES (%s, %s, %s, %s, %s)",
        (compte["id"], data.quartier_id, data.description,
         data.latitude, data.longitude),
        mode="ecrire"
    )
    return {
        "status": "success",
        "demande_id": nouvel_id,
        "message": (
            "Demande enregistree. Les secours ne sont PAS encore prevenus "
            "automatiquement : appelez le 18."
        )
    }


@router.get("/admin/demandes-assistance", tags=["Administration"])
def lister_demandes(admin: dict = Depends(administrateur)):
    return sql(
        "SELECT d.*, u.nom, u.telephone, q.nom AS quartier "
        "FROM demandes_assistance d "
        "JOIN utilisateurs u ON u.id = d.utilisateur_id "
        "JOIN quartiers q ON q.id = d.quartier_id "
        "ORDER BY d.statut = 'traitee', d.`date` DESC"
    )


@router.patch("/admin/demandes-assistance/{demande_id}",
              tags=["Administration"])
def changer_demande(
    demande_id: int,
    data: StatutDemande,
    admin: dict = Depends(administrateur)
):
    verifier_existe("demandes_assistance", demande_id)
    sql("UPDATE demandes_assistance SET statut = %s WHERE id = %s",
        (data.statut, demande_id), mode="ecrire")
    return {"status": "success", "statut": data.statut}


@router.get("/admin/signalements", tags=["Administration"])
def lister_tous_signalements(admin: dict = Depends(administrateur)):
    return sql("SELECT * FROM signalements ORDER BY date_signalement DESC")


@router.patch("/admin/signalements/{signalement_id}", tags=["Administration"])
def valider_signalement(
    signalement_id: int,
    data: StatutSignalement,
    admin: dict = Depends(administrateur)
):
    verifier_existe("signalements", signalement_id)
    sql("UPDATE signalements SET statut = %s WHERE id = %s",
        (data.statut, signalement_id), mode="ecrire")
    return {"status": "success", "statut": data.statut}
