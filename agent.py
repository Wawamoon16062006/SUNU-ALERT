"""Agent SUNU ALERT · Hackathon ISI 2026 : modèle + instructions + outils (outils.py + 7 outils API) + mémoire."""
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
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
    client, MODELE = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=CLE or "absente"), os.getenv("MODELE", "openai/gpt-oss-20b")

INSTRUCTIONS = """Tu es SUNU ALERT, l'agent IA de prévention des inondations au Sénégal. Réponds clairement, en 6 phrases maximum.
Utilise les outils AVANT de répondre, n'invente jamais :
- risque d'un quartier → evaluer_risque_inondation ; situation complète d'une zone → analyser_situation
- quartiers proches d'une position GPS → rechercher_zones_proches ; alertes → consulter_alertes
- notifications → consulter_notifications ; marquer lue → marquer_notification_lue (demande l'id si besoin)
- signaler un problème → enregistrer_signalement ; lire les signalements → consulter_signalements
- heure → heure_dakar ; lieux, définitions → wikipedia ; règlement → chercher_dans_documents
Les données du projet sont SIMULÉES : dis-le toujours, ce n'est jamais une alerte officielle. Positions de quartiers approximatives.
Si un outil échoue, dis-le. Sans position GPS, demande de cliquer sur « Me localiser ».
Risque Moyen : vigilance. Risque Elevé : surélever les biens, éviter les zones inondées, se mettre en hauteur, appeler le 18 ou 1818."""
LANGUES = {"fr": "", "en": "\nLANGUE : réponds en anglais simple.",
           "wo": "\nLANGUE : réponds en wolof simple ; garde les noms de quartiers et mets les niveaux : Faible = Tuuti, Moyen = Diggu, Elevé = Rëy. Si tu doutes d'un mot, écris-le en français."}

# --- API FastAPI -------------------------------------------------------------
API = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
_NOMS = ("dataset.json", "dataset__1_.json", "zones.json", "data/zones.json", "communication/data/zones.json")
DATASET = next((p / n for p in (Path(__file__).parent, Path.cwd()) for n in _NOMS if (p / n).exists()), None)


def appel_api(methode, chemin, corps=None, **params):
    """Vrai appel HTTP. Renvoie (json, None) ou (None, erreur lisible)."""
    try:
        r = requests.request(methode, API + chemin, params=params or None, json=corps, timeout=5)
        r.raise_for_status()
        return r.json(), None
    except requests.exceptions.Timeout:
        return None, f"délai dépassé ({API})"
    except requests.exceptions.ConnectionError:
        return None, f"API injoignable ({API}) : uvicorn communication.main:app --port 8000"
    except requests.exceptions.HTTPError as e:
        return None, f"erreur HTTP {e.response.status_code} : {e.response.text[:120]}"
    except (requests.exceptions.RequestException, ValueError) as e:
        return None, f"réponse invalide : {e}"


def niveau(eau, seuil, pluie):
    """(Faible|Moyen|Elevé, justification) via assess_risk ; ('?', ...) si données incomplètes."""
    try:
        return assess_risk(float(eau), float(seuil), float(pluie or 0))
    except (TypeError, ValueError):
        return "?", "Données insuffisantes."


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
    par_zone = {}
    for a in sorted(alertes, key=lambda a: str(a["timestamp"])):
        par_zone[a["zone_id"]] = a
    return sorted(par_zone.values(), key=lambda a: str(a["timestamp"]), reverse=True)


def resoudre_zone(nom):
    """Nom de quartier (ou zone_id) → (zone_id, erreur)."""
    if DATASET is None:
        return str(nom).strip(), None
    z = ez.chercher_zone(str(nom), ez.charger_mesures(DATASET))
    if len(z) == 1:
        return next(iter(z)), None
    return None, f"aucune zone pour « {nom} »" if not z else f"précisez le quartier : {', '.join(sorted(set(z.values()))[:8])}"


def quartiers():
    """[(« Quartier (Commune) », zone_id)] : depuis le dataset, sinon depuis les zones connues de l'API."""
    if DATASET:
        return sorted({(f"{m['quartier']} ({m['commune']})", m["zone_id"]) for m in ez.charger_mesures(DATASET)})
    z = (appel_api("GET", "/zones")[0] or {}).get("zones", [])
    return sorted({(f"{q['quartier'] or q['zone_id']} ({q['commune']})", q["zone_id"]) for q in z})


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
def rechercher_zones_proches(latitude, longitude, rayon_km=5):
    zones, err = chercher_zones(latitude, longitude, rayon_km)
    if err or not zones:
        return f"Erreur : {err}." if err else f"Aucun quartier surveillé dans {rayon_km} km."
    return f"{len(zones)} quartier(s). DONNÉES SIMULÉES, positions approximatives.\n" + "\n".join(
        f"- {z['quartier']} ({z['commune']}, {z['region']}) à {z['distance_km']} km. Scénarios : " +
        ", ".join(f"{k} → {niveau(s['water_level_cm'], s['alerte_level_cm'], s['precipitation_mm'])[0]}" for k, s in z["scenarios"].items())
        for z in zones[:8])


def consulter_alertes():
    d, err = appel_api("GET", "/alerts")
    zones = dernieres(d["alerts"]) if d else []
    if err or not zones:
        return f"Erreur : {err}." if err else "Aucune alerte enregistrée."
    return f"{d['total_alerts']} alerte(s), {len(zones)} quartier(s) :\n" + "\n".join(
        f"- {a['quartier'] or a['zone_id']} ({a['commune']}) : {a['alert']['alert_level']}, eau {a['water_level_cm']} cm / seuil "
        f"{a['alerte_level_cm']} cm ({_info(a)})" for a in zones[:10])


def consulter_notifications():
    d, err = appel_api("GET", "/notifications")
    if err or not d["notifications"]:
        return f"Erreur : {err}." if err else "Aucune notification."
    return f"{d['total']} notification(s), {d['unread']} non lue(s) :\n" + "\n".join(
        f"- [{'LUE' if n['read'] else 'NON LUE'}] id={n['notification_id']} · {n['quartier'] or n['zone_id']} : {n['message']} ({_info(n)})"
        for n in d["notifications"][::-1][:10])


def marquer_notification_lue(notification_id):
    nid = str(notification_id or "").strip()
    err = appel_api("PATCH", f"/notifications/{nid}/read")[1] if nid else "identifiant manquant"
    return f"Erreur : {err}." if err else "Notification marquée comme lue."


def enregistrer_signalement(zone, description):
    zid, err = resoudre_zone(zone)
    if err or not str(description or "").strip():
        return f"Erreur : {err or 'description manquante'}."
    rapport = dict(report_id=str(uuid4()), zone_id=zid, description=str(description).strip()[:500],
                   timestamp=datetime.now(timezone.utc).isoformat(), source="real", verification_status="unverified")
    try:
        _sauver(rapport)  # d'abord sur disque : rien n'est perdu même si l'API est éteinte
    except OSError as e:
        return f"Erreur : sauvegarde impossible ({e})."
    err = appel_api("POST", "/reports", corps=rapport)[1]
    return (f"Signalement sauvegardé pour {zid} (NON VÉRIFIÉ). API injoignable : envoi automatique à son retour." if err
            else f"Signalement enregistré pour {zid} (citoyen, NON VÉRIFIÉ) et sauvegardé.")


def consulter_signalements(zone):
    zid, err = resoudre_zone(zone)
    rs, err = signalements(zid) if not err else ([], err)
    if err:
        return f"Erreur : {err}."
    return f"{len(rs)} signalement(s) pour {zid} :\n" + "\n".join(
        f"- [{'VÉRIFIÉ' if r['verification_status'] == 'verified' else 'NON VÉRIFIÉ'}] {_info(r)} : {r['description']}" for r in rs[:10]) if rs else f"Aucun signalement pour {zid}."


def analyser_situation(zone):
    zid, err = resoudre_zone(zone)
    synchroniser()
    d, err = appel_api("GET", f"/agent-input/{zid}") if not err else (None, err)
    if err:
        return f"Erreur : {err}."
    ms, rs, lignes = d["measurements"], d["reports"], [f"Situation de {zid} :"]
    if ms:
        m = max(ms, key=lambda m: str(m["timestamp"]))
        niv, just = niveau(m["water_level_cm"], m["alerte_level_cm"], m["precipitation_mm"])
        lignes += [f"- Dernière mesure ({_info(m)}), {'récente' if d['data_fresh'] else 'ANCIENNE, prudence'} : eau {m['water_level_cm']} cm / seuil {m['alerte_level_cm']} cm.",
                   f"- Risque {niv} : {just}", f"- Alerte de l'API : {d['alert']['alert_level']}."]
    else:
        lignes.append("- Aucune mesure reçue (voir evaluer_risque_inondation pour les scénarios du dataset).")
    return "\n".join(lignes + [f"- {len(rs)} signalement(s), {sum(r['verification_status'] == 'verified' for r in rs)} vérifié(s)."])


def _outil(nom, desc, **p):
    return {"type": "function", "function": {"name": nom, "description": desc, "parameters": {
        "type": "object", "properties": {k: {"type": t, "description": k} for k, t in p.items()}, "required": [k for k in p if k != "rayon_km"]}}}


outils.DESCRIPTIONS += [
    _outil("rechercher_zones_proches", "Quartiers surveillés proches d'une position GPS (/nearby-zones).", latitude="number", longitude="number", rayon_km="number"),
    _outil("consulter_alertes", "Alertes d'inondation enregistrées."),
    _outil("consulter_notifications", "Notifications reçues, lues et non lues, avec identifiant."),
    _outil("marquer_notification_lue", "Marque une notification comme lue.", notification_id="string"),
    _outil("enregistrer_signalement", "Enregistre un signalement citoyen pour un quartier.", zone="string", description="string"),
    _outil("consulter_signalements", "Liste les signalements d'un quartier.", zone="string"),
    _outil("analyser_situation", "Analyse un quartier : mesure, risque, alerte, signalements.", zone="string"),
]
outils.FONCTIONS.update({f.__name__: f for f in (rechercher_zones_proches, consulter_alertes, consulter_notifications, marquer_notification_lue,
                                                 enregistrer_signalement, consulter_signalements, analyser_situation)})
# même outil de risque que outils.py, mais qui trouve dataset.json ou dataset__1_.json
outils.FONCTIONS["evaluer_risque_inondation"] = lambda zone, scenario="": (
    ez.evaluer_zone(zone, scenario or None, DATASET) if DATASET else "Erreur : dataset.json introuvable.")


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