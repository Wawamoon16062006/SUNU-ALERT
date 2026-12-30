"""Comptes utilisateurs et validation des signalements (base SQLite : sunu.db)."""
import hashlib
import hmac
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

BASE = Path(os.environ.get("SUNU_DB") or Path(__file__).parent / "sunu.db")

PAYS = {"Sénégal": "+221", "Mali": "+223", "Mauritanie": "+222", "Gambie": "+220", "Guinée": "+224", "Guinée-Bissau": "+245",
        "Côte d'Ivoire": "+225", "Burkina Faso": "+226", "Niger": "+227", "Togo": "+228", "Bénin": "+229", "Cap-Vert": "+238",
        "Cameroun": "+237", "Gabon": "+241", "Maroc": "+212", "Algérie": "+213", "Tunisie": "+216", "France": "+33",
        "Belgique": "+32", "Espagne": "+34", "Italie": "+39", "Canada": "+1", "États-Unis": "+1"}


def _sql(requete, args=()):
    """Exécute une requête, valide, et renvoie les lignes sous forme de dictionnaires."""
    with closing(sqlite3.connect(BASE, timeout=10)) as c:
        c.row_factory = sqlite3.Row
        with c:
            c.execute("""CREATE TABLE IF NOT EXISTS utilisateurs (
                id INTEGER PRIMARY KEY, prenom TEXT, nom TEXT, username TEXT UNIQUE, email TEXT UNIQUE,
                pays TEXT, telephone TEXT, mot_de_passe TEXT, role TEXT DEFAULT 'utilisateur',
                cree_le TEXT DEFAULT CURRENT_TIMESTAMP)""")
            c.execute("CREATE TABLE IF NOT EXISTS validations (report_id TEXT PRIMARY KEY, statut TEXT, par TEXT)")
            return [dict(r) for r in c.execute(requete, args).fetchall()]


def _hacher(mot_de_passe, sel=None):
    """Le mot de passe n'est jamais enregistré : seulement son empreinte salée."""
    sel = sel or os.urandom(16)
    return sel.hex() + "$" + hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode(), sel, 200_000).hex()


def creer_compte(prenom, nom, username, email, pays, telephone, mdp, mdp2, role="utilisateur"):
    """Renvoie None si le compte est créé, sinon le code de l'erreur."""
    prenom, nom = (prenom or "").strip(), (nom or "").strip()
    username, email = (username or "").strip().lower(), (email or "").strip().lower()
    numero = re.sub(r"[\s.\-]", "", telephone or "")
    if not all((prenom, nom, username, email, pays, numero, mdp)):
        return "vide"
    if not re.fullmatch(r"[a-z0-9_.]{3,20}", username):
        return "username"
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", email):
        return "email"
    if pays not in PAYS or not re.fullmatch(r"\d{6,12}", numero):
        return "telephone"
    if len(mdp) < 8:
        return "court"
    if mdp != mdp2:
        return "different"
    try:
        _sql("INSERT INTO utilisateurs (prenom, nom, username, email, pays, telephone, mot_de_passe, role) VALUES (?,?,?,?,?,?,?,?)",
             (prenom, nom, username, email, pays, PAYS[pays] + numero, _hacher(mdp), role))
    except sqlite3.IntegrityError:
        return "existe"
    return None


def verifier_connexion(username, mdp):
    """Renvoie le compte (sans le mot de passe) ou None."""
    r = _sql("SELECT * FROM utilisateurs WHERE username = ?", ((username or "").strip().lower(),))
    if not r:
        return None
    sel = bytes.fromhex(r[0]["mot_de_passe"].split("$")[0])
    if not hmac.compare_digest(_hacher(mdp or "", sel), r[0]["mot_de_passe"]):
        return None
    return {k: v for k, v in r[0].items() if k != "mot_de_passe"}


def lister_utilisateurs():
    return _sql("SELECT prenom, nom, username, email, telephone, role, cree_le FROM utilisateurs ORDER BY id DESC")


def valider(report_id, statut, par):
    _sql("INSERT OR REPLACE INTO validations VALUES (?,?,?)", (report_id, statut, par))


def statuts():
    return {r["report_id"]: r["statut"] for r in _sql("SELECT report_id, statut FROM validations")}