"""Agent SUNU ALERT · Hackathon ISI 2026 : modèle + instructions + outils (outils.py + 7 outils API) + mémoire."""
import atexit
import json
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
Utilise les outils AVANT de répondre, n'invente jamais :
- risque d'un quartier → evaluer_risque_inondation ; situation complète → analyser_situation ; quartiers proches d'un GPS → rechercher_zones_proches
- alertes → consulter_alertes ; notifications → consulter_notifications ; marquer lue → marquer_notification_lue
- signaler un problème → enregistrer_signalement ; lire les signalements → consulter_signalements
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
API = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
_NOMS = ("dataset.json", "dataset (1).json", "dataset__1_.json", "zones.json", "data/zones.json", "communication/data/zones.json")
DATASET = next((p / n for p in (Path(__file__).parent, Path.cwd()) for n in _NOMS if (p / n).exists()), None)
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
    z = ez.chercher_zone(str(nom), ez.charger_mesures(DATASET)) if DATASET else {str(nom).strip(): ""}
    if len(z) == 1:
        return next(iter(z)), None
    return None, f"aucune zone pour « {nom} »" if not z else f"précisez le quartier : {', '.join(sorted(set(z.values()))[:8])}"


def situation(zid, scen="eau_proche_seuil"):
    """Situation d'une zone : mesure la plus récente de l'API, sinon scénario simulé du dataset. dict ou None."""
    live = sorted((x["data"] for x in (appel_api("GET", f"/measurements/{zid}")[0] or {}).get("measurements", [])), key=lambda m: str(m["timestamp"]))
    ds = dataset().get(zid, {})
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


def synchroniser():
    """Renvoie à l'API les signalements sauvegardés qu'elle a perdus (redémarrage)."""
    locaux = _lire()
    for zid in {r["zone_id"] for r in locaux}:
        d, err = appel_api("GET", f"/reports/{zid}")
        if err:
            return
        connus = {r["report_id"] for r in d["reports"]}
        for r in locaux:
            if r["zone_id"] == zid and r["report_id"] not in connus:
                appel_api("POST", "/reports", corps=r)


def signalements(zid):
    """(liste API + fichier sans doublon, erreur si rien d'affichable)."""
    synchroniser()
    d, err = appel_api("GET", f"/reports/{zid}")
    tous = {r["report_id"]: r for r in _lire() + (d or {}).get("reports", []) if r["zone_id"] == zid}
    return sorted(tous.values(), key=lambda r: str(r["timestamp"]), reverse=True), (None if tous else err)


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
    return (f"Signalement sauvegardé pour {zid} (NON VÉRIFIÉ). API injoignable : envoi automatique à son retour." if appel_api("POST", "/reports", corps=rapport)[1]
            else f"Signalement enregistré pour {zid} (citoyen, NON VÉRIFIÉ) et sauvegardé.")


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
    src = "mesure reçue par l'API" if s["src"] == "api" else f"scénario SIMULÉ du dataset ({s['scen']})"
    return (f"Situation de {s['nom']} ({s['commune']}, {s['region']}) : risque {s['niv']}. {s['just']}\n- Eau {s['eau']} cm pour un seuil de {s['seuil']} cm, "
            f"pluie {s['pluie']} mm ({s['ts'][:16]}). Source : {src}.\n- {len(rs)} signalement(s), {sum(r['verification_status'] == 'verified' for r in rs)} vérifié(s).")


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

# --- Boucle de l'agent -------------------------------------------------------
def repondre(question, historique=None, max_etapes=6, langue="fr"):
    """Renvoie (réponse, outils utilisés)."""
    if not CLE_OK:
        return "⚠️ Clé d'API absente : renseignez GROQ_API_KEY dans le fichier .env puis relancez.", []
    messages = [{"role": "system", "content": INSTRUCTIONS + LANGUES.get(langue, "")}, *(historique or []), {"role": "user", "content": question}]
    utilises = []
    for _ in range(max_etapes):
        try:
            msg = client.chat.completions.create(model=MODELE, messages=messages, tools=outils.DESCRIPTIONS).choices[0].message
        except Exception as e:
            return f"Désolé, le modèle ne répond pas ({type(e).__name__}). Vérifiez votre clé et votre connexion.", utilises
        if not msg.tool_calls:
            return msg.content or "", utilises
        messages.append({"role": "assistant", "content": msg.content or "", "tool_calls": [
            {"id": t.id, "type": "function", "function": {"name": t.function.name, "arguments": t.function.arguments}} for t in msg.tool_calls]})
        for t in msg.tool_calls:
            try:
                res = outils.FONCTIONS[t.function.name](**json.loads(t.function.arguments or "{}"))
            except Exception as e:
                res = f"Erreur de l'outil {t.function.name} : {e}"
            utilises.append(t.function.name)
            messages.append({"role": "tool", "tool_call_id": t.id, "content": str(res)[:4000]})
    return "Je n'ai pas réussi à finir. Reformulez la question.", utilises