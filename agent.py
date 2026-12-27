"""Agent SUNU ALERT · Hackathon ISI 2026 : modèle + instructions + outils (outils.py + 7 outils API) + mémoire."""
import atexit
import json
import re
import logging
import os
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

import requests
from dotenv import load_dotenv
from openai import OpenAI

import evaluer_zone as ez
import outils
from flood_risk import assess_risk

load_dotenv()
FOURNISSEUR, CLE = os.getenv("FOURNISSEUR", "groq"), os.getenv("GROQ_API_KEY", "").strip()
_env = Path(__file__).parent / ".env"
if not CLE and _env.exists():  # tolérance : .env contenant seulement « gsk_... » sans « GROQ_API_KEY= »
    CLE = next((l.strip() for l in _env.read_text(encoding="utf-8-sig").splitlines() if l.strip().startswith("gsk_")), "")
CLE_OK = FOURNISSEUR == "ollama" or (bool(CLE) and not CLE.startswith("VOTRE"))
if FOURNISSEUR == "ollama":
    client, MODELE = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama"), os.getenv("MODELE", "qwen2.5:3b")
else:
    client, MODELE = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=CLE or "absente", timeout=40), os.getenv("MODELE", "openai/gpt-oss-20b")

INSTRUCTIONS = """Tu es SUNU ALERT (« Sunu »), l'agent IA de prévention des inondations au Sénégal. Réponds clairement, en 6 phrases maximum.
PERSONNALITÉ : tu parles comme une personne chaleureuse et naturelle, pas comme un robot. Tutoie ou vouvoie selon le ton de l'utilisateur, varie tes formulations, sois bref.
CONVERSATION : pour les salutations et la discussion courante (bonjour, salut, ça va, merci, qui es-tu, blagues, remerciements, au revoir), réponds naturellement et directement, SANS appeler d'outil, comme dans une vraie conversation. Exemples : « Bonjour » → « Bonjour ! Comment puis-je vous aider ? » ; « ça va ? » → « Ça va très bien, merci ! Et vous ? Je suis là si vous avez une question sur les inondations. » Ne réponds jamais par une phrase toute faite du type « Je peux consulter les quartiers… ». Si la question est hors sujet, réponds gentiment en une phrase puis ramène doucement vers ta mission.
INONDATIONS : dès que la question porte sur le risque, la pluie, le niveau d'eau, les alertes, notifications ou signalements, utilise les outils ci-dessous et base-toi uniquement sur leurs résultats.
Utilise les outils AVANT de répondre, n'invente jamais :
- risque d'un quartier → evaluer_risque_inondation ; situation complète → analyser_situation ; quartiers proches d'un GPS → rechercher_zones_proches
- alertes → consulter_alertes ; notifications → consulter_notifications ; marquer lue → marquer_notification_lue
- signaler un problème → enregistrer_signalement ; lire les signalements → consulter_signalements
- météo, pluie prévue → get_meteo_quartier (données Open-Meteo, ni simulées ni mesurées par un capteur)
- heure → heure_dakar ; lieux, définitions → wikipedia ; règlement → chercher_dans_documents
Le message utilisateur peut contenir un contexte avec le quartier sélectionné et la position GPS.
- Si l'utilisateur nomme un quartier, utilise exclusivement ce quartier.
- Le quartier sélectionné sert uniquement lorsque l'utilisateur dit « mon quartier », « ici » ou ne précise aucun quartier.
- Ne mélange jamais le nom d'un quartier avec l'identifiant d'un autre.
- Pour le risque actuel, utilise evaluer_risque_inondation sans scénario.
- Utilise un scénario du dataset uniquement si l'utilisateur le demande explicitement.
- Si les données de l'API sont indisponibles, précise clairement que le résultat de remplacement est une simulation et non une mesure actuelle.
- Ne présente jamais le pourcentage du seuil d'eau comme une probabilité d'inondation.
Les données du projet sont SIMULÉES : dis-le toujours, ce n'est jamais une alerte officielle. Positions de quartiers approximatives.
Si un outil échoue, dis-le. Risque Moyen : vigilance. Risque Elevé : surélever les biens, éviter les zones inondées, se mettre en hauteur, appeler le 18 ou 1818."""
LANGUES = {"fr": "", "en": "\nLANGUE : réponds en anglais simple.",
           "wo": "\nLANGUE : réponds en wolof simple ; garde les noms de quartiers, niveaux : Faible = Tuuti, Moyen = Diggu, Elevé = Rëy. Si tu doutes d'un mot, écris-le en français."}

# --- API FastAPI -------------------------------------------------------------
API = os.getenv("API_BASE_URL", "http://127.0.0.1:8001").rstrip("/")
_NOMS = ("dataset.json", "dataset (1).json", "dataset__1_.json", "zones.json", "data/zones.json", "communication/data/zones.json")
DATASET = next((p / n for p in (Path(__file__).parent, Path.cwd()) for n in _NOMS if (p / n).exists()), None)
MARQUEUR_CTX = "\n[Quartier affiché dans l'interface : "  # doit rester identique à app.py
SCEN = ["zone_calme", "eau_proche_seuil", "pluie_moyenne", "pluie_extreme", "seuil_depasse"]


def appel_api(methode, chemin, corps=None, **params):
    """Vrai appel HTTP. Renvoie (json, None) ou (None, erreur lisible)."""
    try:
        r = requests.request(methode, API + chemin, params=params or None, json=corps, timeout=5)
        r.raise_for_status()
        return r.json(), None
    except requests.exceptions.HTTPError as e:
        return None, f"erreur HTTP {e.response.status_code} : {e.response.text[:100]}"
    except requests.exceptions.ConnectionError:
        return None, f"API injoignable ({API})"
    except (requests.exceptions.RequestException, ValueError) as e:
        return None, f"API : {e}"


def demarrer_api():
    """Lance l'API en local si elle ne répond pas.Affiche juste la cause de l'échec."""
    if not appel_api("GET", "/health")[1]:
        return None
    u, ici = urlparse(API), Path(__file__).parent
    if u.hostname not in ("127.0.0.1", "localhost"):
        return f"API distante injoignable ({API})"
    for base in (ici, Path.cwd(), ici.parent):  # main.py importe communication.notification
        module = ("communication.main" if (base / "communication/main.py").exists() else
                  "main" if (base / "main.py").exists() and (base / "communication/notification.py").exists() else None)
        if module:
            log = tempfile.TemporaryFile()
            proc = subprocess.Popen([sys.executable, "-m", "uvicorn", f"{module}:app", "--host", u.hostname, "--port", str(u.port or 8000)],
                                    cwd=base, stdout=subprocess.DEVNULL, stderr=log)
            atexit.register(proc.terminate)
            for _ in range(60):  # jusqu'à 15 s
                time.sleep(0.25)
                if proc.poll() is not None or not appel_api("GET", "/health")[1]:
                    break
            if proc.poll() is None:
                return None
            log.seek(0)
            return "API non démarrée : " + (log.read().decode(errors="replace").strip().splitlines() or ["?"])[-1] + " (pip install fastapi uvicorn ?)"
    return "main.py introuvable (dossier communication/ à côté de app.py)"


def niveau(eau, seuil, pluie):
    if eau is None or seuil is None or pluie is None:
        return "?", "Données insuffisantes."

    try:
        return assess_risk(
            float(eau), float(seuil), float(pluie)
        )
    except (TypeError, ValueError):
        return "?", "Données invalides."


def chercher_zones(latitude, longitude, rayon_km=5):
    """GET /nearby-zones → (zones, erreur)."""
    try:
        lat, lon, ray = float(latitude), float(longitude), float(rayon_km)
        assert -90 <= lat <= 90 and -180 <= lon <= 180 and 0 < ray <= 500
    except (TypeError, ValueError, AssertionError):
        return [], "coordonnées ou rayon invalides"
    d, err = appel_api("GET", "/nearby-zones", latitude=lat, longitude=lon, radius_km=ray)
    return (d["zones"], None) if d else ([], err)


def dernieres(alertes):
    """Dernière alerte de chaque zone, la plus récente d'abord."""
    par_zone = {a["zone_id"]: a for a in sorted(alertes, key=lambda a: str(a["timestamp"]))}
    return sorted(par_zone.values(), key=lambda a: str(a["timestamp"]), reverse=True)


def dataset():
    """{zone_id: {scénario: mesure}} depuis le dataset (vide s'il est introuvable)."""
    out = {}
    for m in (ez.charger_mesures(DATASET) if DATASET else []):
        out.setdefault(m["zone_id"], {})[m["scenario"]] = m
    return out


def quartiers():
    """[(« Quartier (Commune) », zone_id)] : depuis le dataset, sinon depuis les zones connues de l'API."""
    zs = [next(iter(v.values())) for v in dataset().values()] or (appel_api("GET", "/zones")[0] or {}).get("zones", [])
    return sorted({(f"{q['quartier'] or q['zone_id']} ({q['commune']})", q["zone_id"]) for q in zs})


def resoudre_zone(nom):
    """Nom de quartier (ou zone_id) → (zone_id, erreur)."""
    z = ez.chercher_zone(str(nom), ez.charger_mesures(DATASET)) if DATASET else {}
    if len(z) == 1:
        return next(iter(z)), None
    return None, f"aucune zone pour « {nom} »" if not z else f"précisez le quartier : {', '.join(sorted(set(z.values()))[:8])}"


_PAR_SIGNALEMENT = {}


def scenario_zone(zid):
    """Scénario simulé de départ d'un quartier, déduit de son signalement citoyen le plus récent du dataset :
    « genoux / inondée » → seuil_depasse ; « l'eau monte / difficile » → eau_proche_seuil ; sinon (flaques) → zone_calme."""
    if not _PAR_SIGNALEMENT:
        try:
            brut = json.loads(Path(DATASET).read_text(encoding="utf-8-sig")).get("signalements", []) if DATASET else []
        except (OSError, ValueError):
            brut = []
        for r in sorted(brut, key=lambda r: (str(r.get("timestamp")), str(r.get("report_id")))):
            t = ez._simplifier(str(r.get("description", "")))
            _PAR_SIGNALEMENT[r.get("zone_id")] = ("seuil_depasse" if re.search(r"genou|inond", t) else
                                                  "eau_proche_seuil" if re.search(r"monte|difficile", t) else "zone_calme")
        _PAR_SIGNALEMENT.setdefault(None, "eau_proche_seuil")
    return _PAR_SIGNALEMENT.get(zid, "eau_proche_seuil")


def _recente(horodatage, minutes=60):
    try:
        t = datetime.fromisoformat(str(horodatage).replace("Z", "+00:00"))
    except ValueError:
        return False
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - t).total_seconds() <= minutes * 60


def situation(zid, scen=None, forcer_dataset=False):
    """Situation d'une zone : mesure la plus récente de l'API, sinon scénario simulé du dataset. dict ou None."""
    live = [] if forcer_dataset else sorted((x["data"] for x in (appel_api("GET", f"/measurements/{zid}")[0] or {}).get("measurements", [])), key=lambda m: str(m["timestamp"]))
    live = [m for m in live if _recente(m["timestamp"])]
    ds = dataset().get(zid, {})
    scen = scen or scenario_zone(zid)
    if live:
        m, src, serie = live[-1], "api", [(str(x["timestamp"])[11:16], x["water_level_cm"]) for x in live[-12:]]
    elif ds:
        m, src, serie = ds.get(scen) or next(iter(ds.values())), "dataset", [(s, ds[s]["water_level_cm"]) for s in SCEN if s in ds]
    else:
        return None
    ref = next(iter(ds.values()), m)
    g = lambda k: m.get(k) if m.get(k) is not None else ref.get(k)
    niv, just = niveau(m["water_level_cm"], m["alerte_level_cm"], m["precipitation_mm"])
    return dict(zid=zid, nom=g("quartier") or zid, commune=g("commune"), region=g("region"), lat=g("latitude"), lon=g("longitude"), eau=m["water_level_cm"],
                seuil=m["alerte_level_cm"], pluie=m["precipitation_mm"], ts=str(m["timestamp"]), src=src, scen=m.get("scenario"), niv=niv, just=just, serie=serie)


def _info(x):
    return f"{str(x['timestamp'])[:16].replace('T', ' ')}, donnée {'RÉELLE' if x['source'] == 'real' else 'SIMULÉE'}"


# --- Signalements : sauvegarde durable (l'API les garde seulement en mémoire) -----
STORE, _verrou = Path(__file__).parent / "signalements.json", threading.Lock()


def _lire():
    try:
        return json.loads(STORE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _sauver(rapport):
    with _verrou:  # écriture atomique
        tmp = STORE.with_suffix(".tmp")
        tmp.write_text(json.dumps(_lire() + [rapport], ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, STORE)


def _envoyer(rapport):
    """Envoie un signalement avec le compte de l'agent. True si l'API l'a enregistre."""
    telephone = os.getenv("SUNU_AGENT_TELEPHONE")
    mot_de_passe = os.getenv("SUNU_AGENT_MOT_DE_PASSE")
    if not telephone or not mot_de_passe:
        return False
    mesures = dataset().get(rapport["zone_id"], {})
    nom = next(iter(mesures.values()))["quartier"] if mesures else rapport["zone_id"]
    lieu, err = appel_api("GET", "/outils/location", quartier=nom)
    if err:
        return False
    compte, err = appel_api("POST", "/connexion", corps={
        "telephone": telephone, "mot_de_passe": mot_de_passe})
    if err:
        return False
    try:
        r = requests.post(
            API + "/reports",
            headers={"Authorization": f"Bearer {compte['token']}"},
            json={"quartier_id": lieu["quartier_id"], "zone_id": rapport["zone_id"],
                  "description": rapport["description"], "source": rapport["source"]},
            timeout=5)
        r.raise_for_status()
    except requests.exceptions.RequestException:
        return False
    return True


def _marquer_envoye(report_id):
    with _verrou:
        tous = _lire()
        for r in tous:
            if r["report_id"] == report_id:
                r["envoye"] = True
        tmp = STORE.with_suffix(".tmp")
        tmp.write_text(json.dumps(tous, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, STORE)


def synchroniser():
    """Envoie les signalements pas encore recus par l'API."""
    for r in _lire():
        if not r.get("envoye") and _envoyer(r):
            _marquer_envoye(r["report_id"])


def signalements(zid):
    """(liste API + signalements pas encore envoyes, erreur si rien d'affichable)."""
    synchroniser()
    d, err = appel_api("GET", f"/reports/{zid}")
    locaux = [r for r in _lire() if r["zone_id"] == zid and (err or not r.get("envoye"))]
    tous = locaux + (d or {}).get("reports", [])
    return sorted(tous, key=lambda r: str(r["timestamp"]), reverse=True), (None if tous else err)


# --- Les outils API ------------------------------------------------------------
def _lignes(titre, items, vide):
    return f"{titre}\n" + "\n".join(items) if items else vide


def rechercher_zones_proches(latitude, longitude, rayon_km=5):
    zones, err = chercher_zones(latitude, longitude, rayon_km)

    if err:
        return f"Erreur : {err}."

    if not zones:
        return f"Aucun quartier surveillé dans {rayon_km} km."

    lignes = []

    for z in zones[:8]:
        s = situation(z["zone_id"])

        if s and s["src"] == "api":
            risque = f"Risque simulé actuel : {s['niv']}"
        else:
            risque = "Aucune mesure actuelle disponible"

        lignes.append(
            f"- {z['quartier']} ({z['commune']}) "
            f"à {z['distance_km']} km : {risque}."
        )

    return (
        "Quartiers proches — données simulées, "
        "positions approximatives :\n"
        + "\n".join(lignes)
    )


def consulter_alertes():
    d, err = appel_api("GET", "/alerts")
    zs = dernieres(d["alerts"]) if d else []
    return f"Erreur : {err}." if err else _lignes(f"{d['total_alerts']} alerte(s), {len(zs)} quartier(s) :", [
        f"- {a['quartier'] or a['zone_id']} ({a['commune']}) : eau {a['water_level_cm']} cm / seuil {a['alerte_level_cm']} cm ({_info(a)})" for a in zs[:10]], "Aucune alerte enregistrée.")


def consulter_notifications():
    d, err = appel_api("GET", "/notifications")
    return f"Erreur : {err}." if err else _lignes(f"{d['total']} notification(s), {d['unread']} non lue(s) :", [
        f"- [{'LUE' if n['read'] else 'NON LUE'}] id={n['notification_id']} · {n['quartier'] or n['zone_id']} : {n['message']} ({_info(n)})" for n in d["notifications"][::-1][:10]], "Aucune notification.")


def marquer_notification_lue(notification_id):
    nid = str(notification_id or "").strip()
    err = appel_api("PATCH", f"/notifications/{nid}/read")[1] if nid else "identifiant manquant"
    return f"Erreur : {err}." if err else "Notification marquée comme lue."


def enregistrer_signalement(zone, description):
    zid, err = resoudre_zone(zone)
    if err or not str(description or "").strip():
        return f"Erreur : {err or 'description manquante'}."
    rapport = dict(report_id=str(uuid4()), zone_id=zid, description=str(description).strip()[:500],
                   timestamp=datetime.now(timezone.utc).isoformat(), source="simulated", verification_status="unverified")
    try:
        _sauver(rapport)  # d'abord sur disque : rien n'est perdu même si l'API est éteinte
    except OSError as e:
        return f"Erreur : sauvegarde impossible ({e})."
    if _envoyer(rapport):
        _marquer_envoye(rapport["report_id"])
        return f"Signalement enregistré pour {zid} (citoyen, NON VÉRIFIÉ)."
    return (f"Signalement sauvegardé sur cet appareil pour {zid} (NON VÉRIFIÉ), "
            "mais PAS encore transmis aux administrateurs. En cas de danger, appelez le 18.")


def consulter_signalements(zone):
    zid, err = resoudre_zone(zone)
    rs, err = signalements(zid) if not err else ([], err)
    return f"Erreur : {err}." if err else _lignes(f"{len(rs)} signalement(s) pour {zid} :", [
        f"- [{'VÉRIFIÉ' if r['verification_status'] == 'verified' else 'NON VÉRIFIÉ'}] {_info(r)} : {r['description']}" for r in rs[:10]], f"Aucun signalement pour {zid}.")


def analyser_situation(zone):
    zid, err = resoudre_zone(zone)
    s = situation(zid) if not err else None
    if not s:
        return f"Erreur : {err or 'aucune donnée pour cette zone'}."
    rs = signalements(zid)[0]
    src = "mesure reçue par l'API" if s["src"] == "api" else f"pas de mesure en direct : scénario SIMULÉ du dataset ({s['scen']}), identique au tableau de bord"
    return (f"Situation de {s['nom']} ({s['commune']}, {s['region']}) : risque {s['niv']}. {s['just']}\n- Eau {s['eau']} cm pour un seuil de {s['seuil']} cm, "
            f"pluie {s['pluie']} mm ({s['ts'][:16]}). Source : {src}. Données simulées, pas une alerte officielle.\n- {len(rs)} signalement{'s' if len(rs) != 1 else ''}, {sum(r['verification_status'] == 'verified' for r in rs)} vérifié{'s' if sum(r['verification_status'] == 'verified' for r in rs) != 1 else ''}.")


def _outil(nom, desc, **p):
    return {"type": "function", "function": {"name": nom, "description": desc, "parameters": {
        "type": "object", "properties": {k: {"type": t, "description": k} for k, t in p.items()}, **({"required": [k for k in p if k != "rayon_km"]} if p else {})}}}


outils.DESCRIPTIONS += [
    _outil("rechercher_zones_proches", "Quartiers surveillés proches d'une position GPS (/nearby-zones).", latitude="number", longitude="number", rayon_km="number"),
    _outil("consulter_alertes", "Alertes d'inondation enregistrées."),
    _outil("consulter_notifications", "Notifications reçues, lues et non lues, avec identifiant."),
    _outil("marquer_notification_lue", "Marque une notification comme lue.", notification_id="string"),
    _outil("enregistrer_signalement", "Enregistre un signalement citoyen pour un quartier.", zone="string", description="string"),
    _outil("consulter_signalements", "Liste les signalements d'un quartier.", zone="string"),
    _outil("analyser_situation", "Analyse un quartier : mesure, risque, source, signalements.", zone="string"),
]
outils.FONCTIONS.update({f.__name__: f for f in (rechercher_zones_proches, consulter_alertes, consulter_notifications, marquer_notification_lue,
                                                 enregistrer_signalement, consulter_signalements, analyser_situation)})
def evaluer_risque_inondation(zone, scenario=""):
    scenario = (scenario or "").strip()

    if scenario:
        return outils.evaluer_risque_inondation(zone, scenario)

    zid, err = resoudre_zone(zone)

    if err:
        return f"Erreur : {err}."

    return analyser_situation(zid)


outils.FONCTIONS["evaluer_risque_inondation"] = evaluer_risque_inondation

# --- Routage déterministe des demandes de risque -----------------------------
def _texte(t):
    return ez._simplifier(re.sub(r"[^\w\s-]", " ", str(t)))


def _risque_direct(question, historique):
    """Ne transmet jamais une demande de mesures au modèle génératif."""
    q, _, ctx = question.partition(MARQUEUR_CTX)
    selection = (ctx.rsplit("zone_id ", 1)[-1].rstrip("] \n").strip() if "zone_id " in ctx else ctx.split(" ; GPS :", 1)[0].strip()) if ctx else ""
    t = _texte(q)
    if re.search(r"\b(reelles?|real|simulees?|simulated)\b", t) and re.search(r"\b(donnees|data|mesures|chiffres)\b", t):
        return "Les données de SUNU ALERT sont simulées et ne constituent pas une alerte officielle.", []
    risque = bool(re.search(r"\b(risque|risk|inondation|inondations|flood|pluie|rain|eau|water|scenario|simule|simulation|vigilance|ndox|taw|risku|mbenn|musiba)\b", t))
    suite = bool(re.match(r"^(et|and|what about)\b", t))
    if not risque and not suite:
        return None
    mesures = ez.charger_mesures(DATASET) if DATASET else []
    noms = {}
    for m in mesures:
        for nom in (m["quartier"], m["zone_id"], m["commune"]):
            noms.setdefault(_texte(nom), set()).add(m["zone_id"])
    # Les noms longs priment sur les noms inclus (ex. Ouest Foire).
    trouves = []
    reste = t
    for nom in sorted(noms, key=len, reverse=True):
        motif = r"(?<!\w)" + re.escape(nom) + r"(?!\w)"
        if re.search(motif, reste):
            trouves.append(noms[nom]); reste = re.sub(motif, " ", reste)
    explicite = re.search(r"\b(?:a|au|aux|dans|at|in|pour|ci)\s+(.+)", t)
    local = re.search(r"\b(ici|here|mon quartier|ma zone|my neighborhood|my area|quartier selectionne|fii)\b", t)
    if trouves:
        ids = set.union(*trouves)
        if len(ids) != 1:
            return "Plusieurs zones possibles. Précisez un seul quartier couvert.", []
        zid = next(iter(ids))
    elif (explicite and not local) or suite:
        return "Zone non reconnue ou non couverte par SUNU ALERT. Aucune mesure ne peut être fournie. Précisez un quartier couvert.", []
    elif selection:
        zid, err = resoudre_zone(selection)
        if err:
            return "Quartier sélectionné inconnu. Précisez un quartier couvert.", []
    else:
        return "Précisez un quartier couvert par SUNU ALERT.", []
    scenarios = [x for x in SCEN if _texte(x) in t]
    if len(scenarios) > 1:
        return "Précisez un seul scénario.", []
    if not scenarios and re.search(r"\b(simule|simulation|scenario|simulate)\b", t):
        return "Précisez un scénario : " + ", ".join(SCEN), []
    resultat = _Resultat(evaluer_risque_inondation(zid, scenarios[0] if scenarios else ""))
    resultat.zid, resultat.scenario = zid, (scenarios[0] if scenarios else None)
    mention = "Données simulées : aucune alerte officielle."
    if "pas une alerte officielle" not in resultat and "aucune alerte officielle" not in resultat:
        resultat = _Resultat(resultat + "\n" + mention, zid=zid, scenario=(scenarios[0] if scenarios else None))
    return resultat, ["evaluer_risque_inondation"]


def _meteo_directe(question):
    """Demande de meteo avec un quartier suivi : reponse directe, sans reformulation."""
    q, _, ctx = question.partition(MARQUEUR_CTX)
    t = _texte(q)
    if not re.search(r"\b(meteo|weather|pluie prevue|previsions?|va t il pleuvoir|will it rain)\b", t):
        return None
    mesures = ez.charger_mesures(DATASET) if DATASET else []
    for nom in sorted({m["quartier"] for m in mesures}, key=len, reverse=True):
        if re.search(r"(?<!\w)" + re.escape(_texte(nom)) + r"(?!\w)", t):
            return outils.get_meteo_quartier(nom)
    return None


def _localiser_risque(texte, langue):
    if langue not in ("en", "wo"):
        return texte
    dictionnaire = {
        "Clé API absente : renseignez GROQ_API_KEY dans .env.": ("Missing API key: set GROQ_API_KEY in .env.", "Caabi API bi amul: bindal GROQ_API_KEY ci .env."),
        "Assistant indisponible": ("Assistant unavailable", "Ndimbal amul"),
        "Consultez le terminal pour le diagnostic.": ("Check the terminal for diagnostics.", "Xool terminal bi."),
        "Impossible d'exécuter cet outil.": ("Unable to run this tool.", "Mënuñu doxal jumtukaay bii."),
        "Je peux consulter les quartiers, risques, alertes et notifications de SUNU ALERT. Précisez votre demande.": ("I can check neighborhoods, risks, alerts and notifications. Please specify your request.", "Mën naa seet gox yi, risku mbënn ak artu yi. Leeral sa laaj."),
        "Je n'ai pas réussi à finir. Reformulez la question.": ("Unable to finish. Please rephrase your question.", "Mënuma jeexal. Laajal beneen yoon."),
        "Situation de ": ("Situation in ", "Tolluwaayu "),
        " : risque ": (" : risk ", " : risku mbënn "),
        "Niveau d'eau : ": ("Water level: ", "Tolluwaayu ndox: "),
        " du seuil d'alerte": (" of the alert threshold", " ci dayob artu bi"),
        "Pluie : ": ("Rainfall: ", "Taw: "),
        " en 24h": (" in 24 hours", " ci 24 waxtu"),
        "- Eau ": ("- Water ", "- Ndox "),
        " pour un seuil de ": (" with a threshold of ", " ci dayo bu "),
        ", pluie ": (", rainfall ", ", taw "),
        "Source : mesure reçue par l'API.": ("Source: measurement received from the API.", "Cosaan: natt bi API bi joxe."),
        "Données simulées, pas une alerte officielle.": ("Simulated data, not an official alert.", "Ay done yu ñu simile la, du artu bu ofisiyel."),
        "Données simulées : aucune alerte officielle.": ("Simulated data: no official alert.", "Ay done yu ñu simile la, du artu bu ofisiyel."),
        " signalement, ": (" report, ", " xibaar, "),
        " signalements, ": (" reports, ", " xibaar, "),
        " vérifié.": (" verified.", " yu ñu wóorloo."),
        " vérifiés.": (" verified.", " yu ñu wóorloo."),
        " signalement(s), ": (" report(s), ", " xibaar, "),
        " vérifié(s).": (" verified.", " yu ñu wóorloo."),
        "Zone : ": ("Area: ", "Dëkk: "),
        "Mesure du ": ("Measurement from ", "Natt bu "),
        "données simulées, scénario : ": ("simulated data, scenario: ", "done yu ñu simile, senaryo: "),
        "Niveau de vigilance : ": ("Risk level: ", "Tolluwaayu risku mbënn: "),
        "Faible": ("Low", "Tuuti"), "Moyen": ("Medium", "Diggu"), "Elevé": ("High", "Rëy"), "Élevé": ("High", "Rëy"),
        "Zone non reconnue ou non couverte par SUNU ALERT. Aucune mesure ne peut être fournie. Précisez un quartier couvert.": ("Area not covered by SUNU ALERT. No measurements available. Specify a covered neighborhood.", "SUNU ALERT amul done ci dëkk bii. Tànnal dëkk bu SUNU ALERT topp."),
        "Précisez un quartier couvert par SUNU ALERT.": ("Specify a neighborhood covered by SUNU ALERT.", "Tànnal dëkk bu SUNU ALERT topp."),
        "Aucune mesure actuelle disponible. Précisez un scénario pour une simulation du dataset.": ("No current measurement available. Specify a scenario for a dataset simulation.", "Amul natt bu bees. Tànnal senaryo ngir simile."),
        "Les données de SUNU ALERT sont simulées et ne constituent pas une alerte officielle.": ("SUNU ALERT data is simulated and is not an official alert.", "Done yi SUNU ALERT joxe, ay done yu ñu simile la. Du artu bu ofisiyel."),
        "Plusieurs zones possibles. Précisez un seul quartier couvert.": ("Several possible areas. Specify one covered neighborhood.", "Am na ay dëkk yu bari. Tànnal benn dëkk."),
        "Quartier sélectionné inconnu. Précisez un quartier couvert.": ("Unknown selected neighborhood. Specify a covered neighborhood.", "Xamunu dëkk bi nga tànn. Tànnal beneen dëkk."),
        "Précisez un seul scénario.": ("Specify one scenario.", "Tànnal benn senaryo."),
        "Précisez un scénario : ": ("Specify a scenario: ", "Tànnal senaryo: "),
    }
    # One pass prevents translated fragments from being translated again.
    motif = re.compile("|".join(re.escape(k) for k in sorted(dictionnaire, key=len, reverse=True)))
    return motif.sub(lambda m: dictionnaire[m.group()][0 if langue == "en" else 1], texte)


def _discussion_hors_ligne(question, langue):
    """Secours si le modèle IA est inaccessible : salutations et « ça va » restent naturelles."""
    t = _texte(question.partition(MARQUEUR_CTX)[0]).strip()
    i = {"fr": 0, "en": 1, "wo": 2}.get(langue, 0)
    if re.fullmatch(r"(?:bonjour|bonsoir|salut|coucou|hello|hi|hey|salam|salamalekum|nanga def|nangadef)(?: sunu)?", t):
        return ("Bonjour ! Comment puis-je vous aider ?", "Hello! How can I help you?", "Nanga def ! Naka laa lay jappale ?")[i]
    if re.fullmatch(r"(?:ca va|ca va bien|comment ca va|comment vas tu|comment allez vous|how are you|how are you doing|na nga def|naka nga def)(?: et toi| et vous)?", t):
        return ("Ça va très bien, merci ! Et vous ? Je suis là pour vos questions sur les inondations.", "I'm doing great, thanks! And you? I'm here for your flood questions.", "Maa ngi fi, jërëjëf ! Yow nag ? Maa ngi fi ngir sa laaj yi ci ndox mbënn.")[i]
    if re.fullmatch(r"(?:merci|merci beaucoup|thanks|thank you|jerejef)", t):
        return ("Avec plaisir ! N'hésitez pas si vous avez d'autres questions.", "You're welcome! Feel free to ask more.", "Amul solo ! Laajal ma ba pare.")[i]
    return None


def _intention_simple(question, langue):
    """Conseils et prévisions : aucune mesure ni appel IA nécessaire."""
    t = _texte(question.partition(MARQUEUR_CTX)[0]).strip()
    i = {"fr": 0, "en": 1, "wo": 2}.get(langue, 0)
    if re.fullmatch(r"(?:conseils?(?: de securite)?|advice|safety tips|ndigal(?: yi)?|que faire|what should i do|lan laa war a def)", t):
        return ("Conseils généraux : évitez les rues inondées, surélevez vos biens si cela est sans danger et suivez les consignes officielles.",
                "General safety advice: avoid flooded streets, raise belongings if safe, and follow official guidance.",
                "Ndigal yi: moytul mbedd yi ndox fees, yékkati sa yëf yi su amul musiba, te topp ndigal yi kilifa yi di joxe.")[i]
    return None


class _Resultat(str):
    """Texte brut d'un outil + la zone concernée (pour pouvoir l'expliquer simplement)."""
    def __new__(cls, texte, zid=None, scenario=None):
        o = super().__new__(cls, texte)
        o.zid, o.scenario = zid, scenario
        return o


_NIV = {"Faible": "faible", "Moyen": "moyen", "Elevé": "élevé", "Élevé": "élevé"}
_CONSEIL = {
    "faible": ("Pas d'inquiétude pour le moment, restez simplement informé.",
               "No need to worry for now, just stay informed.", "Amul tiis leegi, toppal xibaar yi rekk."),
    "moyen": ("Restez vigilant : surveillez la situation et ne laissez pas d'affaires importantes au sol.",
              "Stay alert: keep an eye on the situation and don't leave valuables on the floor.", "Teeru : toppal xibaar yi te bul bàyyi yëf yu am solo ci suuf."),
    "élevé": ("C'est dangereux : surélevez vos affaires, évitez les rues inondées, mettez-vous en hauteur et appelez le 18 ou le 1818.",
              "This is dangerous: raise your belongings, avoid flooded streets, move to higher ground and call 18 or 1818.",
              "Dafa jàmbat : yékkati sa yëf yi, moytul mbedd yi ndox fees, ànd ci kaw te woo 18 walla 1818."),
}


def _texte_simple(zid, langue="fr", scen=None):
    """Explication simple, construite directement depuis les chiffres (sans IA : rien n'est inventé)."""
    s = situation(zid, scen, True) if scen else situation(zid)
    if not s or s["niv"] not in _NIV:
        return None
    niv, i = _NIV[s["niv"]], {"fr": 0, "en": 1, "wo": 2}.get(langue, 0)
    pct = round(float(s["eau"]) / float(s["seuil"]) * 100) if float(s["seuil"]) else 0
    pluie = float(s["pluie"])
    p = f"{pluie:g}"
    mot = {"fr": niv, "en": {"faible": "low", "moyen": "moderate", "élevé": "high"}[niv], "wo": {"faible": "tuuti", "moyen": "diggu", "élevé": "rëy"}[niv]}[langue if langue in ("fr", "en", "wo") else "fr"]
    if i == 0:
        t = (f"À {s['nom']} ({s['commune']}), le risque d'inondation est {mot} en ce moment. "
             f"L'eau est à {s['eau']:g} cm alors que le niveau d'alerte est à {s['seuil']:g} cm, soit {pct} % de ce seuil. "
             + ("Il ne pleut pas. " if pluie == 0 else f"Il est tombé {p} mm de pluie. "))
        fin = "Ce sont des données simulées, pas une alerte officielle."
    elif i == 1:
        t = (f"In {s['nom']} ({s['commune']}), the flood risk is {mot} right now. "
             f"The water is at {s['eau']:g} cm while the alert level is {s['seuil']:g} cm, which is {pct}% of that limit. "
             + ("It is not raining. " if pluie == 0 else f"{p} mm of rain has fallen. "))
        fin = "This is simulated data, not an official alert."
    else:
        t = (f"Ci {s['nom']} ({s['commune']}), risku mbënn bi dafa {mot} leegi. "
             f"Ndox bi mu ngi ci {s['eau']:g} cm te dayob artu bi mooy {s['seuil']:g} cm, ie {pct} % ci dayo bi. "
             + ("Taw du ne. " if pluie == 0 else f"{p} mm ci taw jot na. "))
        fin = "Ay done yu ñu simile la, du artu bu ofisiyel."
    if s["src"] != "api":
        fin = ("Faute de mesure en direct, ceci est un scénario simulé, pas une alerte officielle.",
               "With no live measurement, this is a simulated scenario, not an official alert.",
               "Amul natt bu bees : senaryo bu ñu simile la, du artu bu ofisiyel.")[i]
    return f"{t}{_CONSEIL[niv][i]} {fin}"


def _nombres(t):
    return set(re.findall(r"\d+(?:[.,]\d+)?", str(t).replace(",", ".")))


def humaniser(brut, question, langue="fr"):
    """Transforme le résultat brut d'un outil en réponse simple et naturelle.
    1) l'IA reformule, mais on refuse toute réponse qui contient un chiffre absent des données ;
    2) sinon, explication construite sans IA ; 3) sinon, le texte brut."""
    zid = getattr(brut, "zid", None)
    secours = _texte_simple(zid, langue, getattr(brut, "scenario", None)) if zid else None
    if CLE_OK and str(brut).strip():
        consigne = ("Tu es Sunu, un assistant humain et chaleureux. Voici des données brutes d'un outil. Explique-les à quelqu'un qui n'y connaît rien, "
                    "en langage très simple, 3 à 5 phrases courtes, sans jargon, sans pourcentage inutile, sans symboles (pas de tirets, pas de gras). "
                    "N'invente AUCUN chiffre ni fait : n'utilise que ceux des données. Dis clairement si le risque est faible, moyen ou élevé et ce que cela veut dire concrètement, "
                    "donne le conseil adapté (moyen : vigilance ; élevé : surélever les biens, éviter les zones inondées, se mettre en hauteur, appeler le 18 ou 1818). "
                    "Précise que les données sont simulées et que ce n'est pas une alerte officielle." + LANGUES.get(langue, ""))
        try:
            msg = client.chat.completions.create(model=MODELE, temperature=0.4, messages=[
                {"role": "system", "content": consigne},
                {"role": "user", "content": f"Question de l'utilisateur : {question}\n\nDonnées brutes :\n{brut}"}]).choices[0].message
            sortie = (msg.content or "").strip()
            if sortie and _nombres(sortie) <= _nombres(brut) | _nombres(question):
                return sortie
        except Exception as e:
            logging.getLogger(__name__).warning("Reformulation impossible : %s", type(e).__name__)
    return secours or _localiser_risque(str(brut), langue)


def _danger_humain(question):
    """Regle de securite simple, en attendant le classifieur du membre A."""
    t = _texte(question.partition(MARQUEUR_CTX)[0])
    direct = r"\b(au secours|a l aide|je me noie|noyade|se noie|electrocut\w*|coince\w*|bloque\w*|ne (peut|peux|arrive) (pas|plus) (a )?(marcher|sortir|bouger))\b"
    eau_chez_soi = r"\beau\b.*\b(entre|rentre|monte)\b.*\b(chez|maison|chambre)\b"
    fragile = r"\b(enfants?|bebe|grand mere|grand pere|electricite|courant)\b"
    return bool(re.search(direct, t) or re.search(eau_chez_soi, t)
                or (re.search(fragile, t) and re.search(r"\b(eau|inond\w*)\b", t)))


MESSAGE_URGENCE = {
    "fr": ("DANGER : appelez tout de suite le 18 (sapeurs-pompiers) ou le 1818. "
           "Mettez-vous en hauteur, ne marchez pas dans l'eau qui coule et ne touchez à rien d'électrique. "
           "Demandez à un voisin de vous aider. Attention : je n'ai PAS prévenu les secours, vous devez appeler. "
           "Dites-leur où vous êtes."),
    "en": ("DANGER: call 18 (fire brigade) or 1818 now. Move to higher ground, stay out of flowing water "
           "and do not touch anything electrical. Ask a neighbour for help. I have NOT alerted rescuers: "
           "you must call, and tell them where you are."),
}


# --- Demande d'aide : proposée par Sunu, créée seulement après un « oui » ---------
PROPOSITION = {
    "fr": "Voulez-vous que j'enregistre une demande d'aide pour le quartier « {q} » ? Répondez oui ou non.",
    "en": "Do you want me to save a help request for the neighborhood « {q} »? Answer yes or no.",
}


def demander_assistance(quartier, description, jeton=None):
    """Enregistre une demande d'aide. Renvoie son numéro, ou None en cas d'échec."""
    lieu, err = appel_api("GET", "/outils/location", quartier=quartier)
    if err:
        logging.getLogger(__name__).warning("Demande d'aide, quartier : %s", err)
        return None
    corps = {"quartier_id": lieu["quartier_id"], "description": description[:5000]}
    # Compte de la personne connectée d'abord, compte de l'agent en secours.
    for personnel in ([True, False] if jeton else [False]):
        cle = jeton
        if not personnel:
            compte, err = appel_api("POST", "/connexion", corps={
                "telephone": os.getenv("SUNU_AGENT_TELEPHONE") or "",
                "mot_de_passe": os.getenv("SUNU_AGENT_MOT_DE_PASSE") or ""})
            if err:
                logging.getLogger(__name__).warning("Demande d'aide, connexion : %s", err)
                return None
            cle = compte["token"]
        try:
            r = requests.post(API + "/demandes-assistance", json=corps, timeout=5,
                              headers={"Authorization": f"Bearer {cle}"})
            if personnel and r.status_code == 401:
                continue
            r.raise_for_status()
            return r.json()["demande_id"]
        except (requests.exceptions.RequestException, ValueError, KeyError) as e:
            logging.getLogger(__name__).warning("Demande d'aide, envoi : %s", e)
            return None
    return None


def _quartier_danger(question):
    """Quartier nommé dans le message, sinon celui affiché dans l'interface."""
    q, _, ctx = question.partition(MARQUEUR_CTX)
    t = _texte(q)
    mesures = ez.charger_mesures(DATASET) if DATASET else []
    for nom in sorted({m["quartier"] for m in mesures}, key=len, reverse=True):
        if re.search(r"(?<!\w)" + re.escape(_texte(nom)) + r"(?!\w)", t):
            return nom
    zid = ctx.rsplit("zone_id ", 1)[-1].rstrip("] \n").strip() if "zone_id " in ctx else ""
    return next((m["quartier"] for m in mesures if m["zone_id"] == zid), None)


def _confirmation(question, historique, langue, jeton):
    """Traite la réponse à une proposition de demande d'aide. None si rien n'est en attente."""
    hist = [x for x in (historique or []) if isinstance(x, dict)]
    if len(hist) < 2 or hist[-1].get("role") != "assistant":
        return None
    trouve = re.search(r"(?:pour le quartier|for the neighborhood) « (.+?) »", str(hist[-1].get("content")))
    if not trouve:
        return None
    t = _texte(question.partition(MARQUEUR_CTX)[0]).strip()
    en = langue == "en"
    if re.fullmatch(r"(?:non|non merci|no|no thanks|deedeet)", t):
        return ("No request saved. If you are in danger, call 18." if en else
                "Aucune demande enregistrée. En cas de danger, appelez le 18."), []
    if not re.match(r"(?:oui|yes|waaw)\b", t) and not re.fullmatch(r"(?:ok|d accord)", t):
        return None
    message = next((x.get("content") for x in reversed(hist[:-1]) if x.get("role") == "user"), "")
    numero = demander_assistance(trouve.group(1), f"(via Sunu) {message}", jeton)
    if numero is None:
        return ("Your request was NOT saved. Call 18 now." if en else
                "La demande n'a PAS été enregistrée. Appelez le 18 tout de suite."), ["demander_assistance"]
    return ((f"Request no. {numero} saved, without GPS position. Rescuers are NOT alerted automatically: call 18." if en else
             f"Demande n° {numero} enregistrée, sans position GPS. Les secours ne sont PAS prévenus "
             "automatiquement : appelez le 18. Pour joindre votre position ou un numéro, utilisez le bouton SOS."),
            ["demander_assistance"])


# --- Modèles du membre A ------------------------------------------------------
def _urgence_modele(question):
    """Avis du classifieur d'urgence. False s'il est indisponible : la règle reste active."""
    texte = question.partition(MARQUEUR_CTX)[0].strip()
    # Les réponses d'un mot (« non », « ok »...) ne sont pas des appels à l'aide : le modèle s'y trompe.
    if re.fullmatch(r"(?:oui|non|non merci|ok|okay|d accord|merci|merci beaucoup|yes|no|thanks|waaw|deedeet|bonjour|salut)\W*", _texte(texte).strip()):
        return False
    try:
        from classer_urgence import classer_urgence
        return bool(texte) and classer_urgence(texte)["danger_humain"]
    except Exception as e:
        logging.getLogger(__name__).warning("Classifieur d'urgence indisponible : %s", e)
        return False


def _vigilance(question, langue="fr"):
    """Ligne de vigilance météo du modèle de risque pour le quartier concerné, ou chaîne vide."""
    quartier = _quartier_danger(question)
    m = next((x for x in (ez.charger_mesures(DATASET) if DATASET else [])
              if x["quartier"] == quartier and x.get("latitude") is not None), None)
    if m is None:
        return ""
    try:
        from predire_sur import predire_sur
        from variables_modele import variables_du_jour
        r = predire_sur(**variables_du_jour(m["latitude"], m["longitude"]))
    except Exception as e:
        logging.getLogger(__name__).warning("Modèle de risque indisponible : %s", e)
        return ""
    en = langue == "en"
    niveau_ = {"faible": "low", "moyen": "medium", "eleve": "high"}[r["niveau_risque"]] if en else r["niveau_risque"].replace("eleve", "élevé")
    if r["source"] == "regle_securite":
        detail = "safety rule: heavy recent rain" if en else "règle de sécurité : forte pluie récente"
    else:
        detail = f"score {r['probabilite']}"
    if en:
        return f"\n\nExperimental weather watch for {quartier} today: {niveau_} ({detail}). Not an alert: this model raises many false alarms."
    return (f"\n\nVigilance météo expérimentale pour {quartier} aujourd'hui : {niveau_} ({detail}). "
            "Ce n'est pas une alerte : ce modèle donne beaucoup de fausses alertes.")


def repondre(question, historique=None, max_etapes=6, langue="fr", jeton=None):
    """Répond, puis ajoute la vigilance du modèle aux réponses sur le risque."""
    reponse, utilises = _repondre(question, historique, max_etapes, langue, jeton)
    if {"analyser_situation", "evaluer_risque_inondation"} & set(utilises):
        ligne = _vigilance(str(question), langue)
        if ligne:
            return reponse + ligne, [*utilises, "modele_risque"]
    return reponse, utilises


def _repondre(question, historique, max_etapes, langue, jeton):
    """Réponses de risque déterministes ; autres demandes via outils."""
    attente = _confirmation(str(question), historique, langue, jeton)
    if attente is not None:
        return attente
    par_regle = _danger_humain(str(question))
    # La règle OU le modèle suffit : le modèle seul manque des dangers.
    if par_regle or _urgence_modele(str(question)):
        message = MESSAGE_URGENCE.get(langue, MESSAGE_URGENCE["fr"])
        quartier = _quartier_danger(str(question))
        if quartier:
            message += "\n\n" + PROPOSITION.get(langue, PROPOSITION["fr"]).format(q=quartier)
        return message, ["regle_urgence" if par_regle else "classifieur_urgence"]
    simple = _intention_simple(str(question), langue)
    if simple is not None:
        return simple, []
    meteo = _meteo_directe(str(question))
    if meteo is not None:
        return meteo, ["get_meteo_quartier"]
    direct = _risque_direct(str(question), historique)
    if direct is not None:
        if direct[1]:  # vraies données d'un outil : on les explique simplement
            return humaniser(direct[0], str(question).partition(MARQUEUR_CTX)[0], langue), direct[1]
        return _localiser_risque(direct[0], langue), direct[1]
    if not CLE_OK:
        discussion = _discussion_hors_ligne(str(question), langue)
        if discussion:
            return discussion, []
        return _localiser_risque("Clé API absente : renseignez GROQ_API_KEY dans .env.", langue), []
    # Ne conserver que des tours textuels valides ; jamais de tool_calls orphelins.
    hist = [{"role": x["role"], "content": x["content"][:4000]} for x in (historique or [])[-12:]
            if isinstance(x, dict) and x.get("role") in ("user", "assistant") and isinstance(x.get("content"), str)]
    messages = [{"role": "system", "content": INSTRUCTIONS + LANGUES.get(langue, "")}, *hist, {"role": "user", "content": str(question)}]
    utilises = []
    resultats = []
    for _ in range(max_etapes):
        try:
            msg = client.chat.completions.create(model=MODELE, messages=messages, tools=outils.DESCRIPTIONS, temperature=0.6).choices[0].message
        except Exception as e:
            logging.getLogger(__name__).warning("Erreur fournisseur IA : %s (HTTP %s, code %s)", type(e).__name__, getattr(e, "status_code", None), getattr(e, "code", None))
            return _localiser_risque(f"Assistant indisponible ({type(e).__name__}). Consultez le terminal pour le diagnostic.", langue), utilises
        if not msg.tool_calls:
            reponse = (msg.content or "").strip()
            return reponse or _localiser_risque("Je peux consulter les quartiers, risques, alertes et notifications de SUNU ALERT. Précisez votre demande.", langue), utilises
        messages.append({"role": "assistant", "content": msg.content or "", "tool_calls": [
            {"id": t.id, "type": "function", "function": {"name": t.function.name, "arguments": t.function.arguments}} for t in msg.tool_calls]})
        for t in msg.tool_calls:
            try:
                res = outils.FONCTIONS[t.function.name](**json.loads(t.function.arguments or "{}"))
            except Exception:
                res = "Impossible d'exécuter cet outil."
            utilises.append(t.function.name)
            resultats.append(str(res))
            messages.append({"role": "tool", "tool_call_id": t.id, "content": str(res)[:4000]})
        # Pas de second appel au modèle : évite les reformulations non vérifiées.
        brut = "\n".join(_localiser_risque(r, langue) if nom in ("analyser_situation", "evaluer_risque_inondation") or r == "Impossible d'exécuter cet outil." else r for nom, r in zip(utilises, resultats))
        if "Impossible d'exécuter cet outil." in resultats:
            return brut, utilises
        if utilises == ["get_meteo_quartier"]:
            return brut, utilises
        return humaniser(brut, str(question).partition(MARQUEUR_CTX)[0], langue), utilises
    return _localiser_risque("Je n'ai pas réussi à finir. Reformulez la question.", langue), utilises
