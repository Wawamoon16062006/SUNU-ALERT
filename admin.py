"""Page administrateur SUNU ALERT. API sur le port 8001, puis : python admin.py"""
import html
import json
import os

import gradio as gr
import requests
from dotenv import load_dotenv

load_dotenv()
API = os.getenv("API_BASE_URL", "http://127.0.0.1:8001").rstrip("/")

COL_DEMANDES = ["N°", "Statut", "Date", "Nom", "Téléphone", "Quartier", "Description", "Position GPS"]
COL_SIGNALEMENTS = ["N°", "Statut", "Date", "Zone", "Description", "Source"]


def appel(methode, chemin, jeton=None, corps=None):
    """Renvoie (données, None) ou (None, message d'erreur)."""
    entetes = {"Authorization": f"Bearer {jeton}"} if jeton else {}
    try:
        r = requests.request(methode, API + chemin, headers=entetes, json=corps, timeout=10)
    except requests.exceptions.RequestException:
        return None, f"API injoignable ({API}). Lancez-la, puis réessayez."
    if r.status_code == 401:
        return None, ("Téléphone ou mot de passe incorrect." if chemin == "/connexion"
                      else "Session expirée : rechargez la page et reconnectez-vous.")
    if r.status_code == 403:
        return None, "Ce compte n'est pas administrateur."
    if not r.ok:
        return None, f"Erreur {r.status_code} de l'API."
    return r.json(), None


def date(valeur):
    return str(valeur or "")[:16].replace("T", " ")


PAGE_CARTE = """<!doctype html><meta charset="utf-8">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>html,body,#c{height:100%;margin:0;font-family:sans-serif}</style>
<div id="c">Carte indisponible : vérifiez la connexion Internet.</div>
<script>
const points = __POINTS__;
const c = document.getElementById('c'); c.textContent = '';
const carte = L.map(c).setView([14.75, -17.35], 11);
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',
  {attribution: '&copy; OpenStreetMap', referrerPolicy: 'origin'}).addTo(carte);
const marques = points.map(p => L.circleMarker([p.lat, p.lon],
  {radius: 10, color: p.attente ? '#e11d48' : '#64748b', fillOpacity: .7}).addTo(carte).bindPopup(p.texte));
if (marques.length) carte.fitBounds(L.featureGroup(marques).getBounds().pad(.3), {maxZoom: 14});
</script>"""


def carte(demandes):
    """Carte des demandes avec position. Les textes des citoyens sont échappés."""
    points = [{"lat": float(d["latitude"]), "lon": float(d["longitude"]), "attente": d["statut"] == "en_cours",
               "texte": f"<b>Demande n° {d['id']}</b> · {html.escape(str(d['quartier']))}<br>"
                        f"{html.escape(str(d['description'])[:200])}"}
              for d in demandes if d.get("latitude") is not None and d.get("longitude") is not None]
    page = PAGE_CARTE.replace("__POINTS__", json.dumps(points).replace("<", "\\u003c"))
    sans = len(demandes) - len(points)
    return (f"<iframe title='Carte des demandes' style='width:100%;height:420px;border:0' "
            f"srcdoc='{html.escape(page, quote=True)}'></iframe>"
            f"<p>Rouge : à traiter. Gris : traitée. {sans} demande(s) sans position GPS, absente(s) de la carte.</p>")


def chiffres(demandes, signalements):
    valeurs = [("Demandes à traiter", sum(d["statut"] == "en_cours" for d in demandes), "#e11d48"),
               ("Demandes traitées", sum(d["statut"] == "traitee" for d in demandes), "#10b981"),
               ("Signalements à vérifier", sum(s["statut"] == "en_attente" for s in signalements), "#f59e0b")]
    return "<div style='display:flex;gap:12px;flex-wrap:wrap'>" + "".join(
        f"<div style='flex:1;min-width:180px;border:1px solid #8884;border-top:5px solid {c};border-radius:12px;padding:12px 16px'>"
        f"<div style='font-size:2rem;font-weight:800'>{n}</div>{titre}</div>" for titre, n, c in valeurs) + "</div>"


def actualiser(jeton):
    """Recharge les deux listes."""
    rien = (gr.update(),) * 5
    if not jeton:
        return rien + ("",)
    demandes, err1 = appel("GET", "/admin/demandes-assistance", jeton)
    signalements, err2 = appel("GET", "/admin/signalements", jeton)
    if err1 or err2:
        return rien + (f"⚠️ {err1 or err2} Les listes affichées ne sont pas à jour.",)
    lignes_d = [[d["id"], d["statut"], date(d.get("date")), d["nom"], d["telephone"], d["quartier"], d["description"],
                 f"{d['latitude']}, {d['longitude']}" if d.get("latitude") is not None else "non jointe"]
                for d in demandes]
    lignes_s = [[s["id"], s["statut"], date(s.get("date_signalement")), s.get("zone_id") or s.get("quartier_id"),
                 s["description"], s.get("source")] for s in signalements]
    return (gr.update(value=lignes_d or None),
            gr.update(choices=[d["id"] for d in demandes if d["statut"] == "en_cours"]),
            gr.update(value=lignes_s or None),
            gr.update(choices=[s["id"] for s in signalements]),
            carte(demandes),
            chiffres(demandes, signalements))


def connecter(telephone, mot_de_passe):
    echec = lambda m: (None, m, gr.update(visible=True), gr.update(visible=False), "")
    compte, err = appel("POST", "/connexion", corps={"telephone": (telephone or "").strip(),
                                                     "mot_de_passe": mot_de_passe or ""})
    if err:
        return echec(err)
    if compte.get("role") != "admin":
        return echec("Ce compte n'est pas administrateur.")
    return compte["token"], "", gr.update(visible=False), gr.update(visible=True), ""


def traiter(jeton, numero):
    if numero is None:
        return "Choisissez le numéro d'une demande."
    _, err = appel("PATCH", f"/admin/demandes-assistance/{int(numero)}", jeton, {"statut": "traitee"})
    return err or f"Demande n° {int(numero)} marquée traitée."


def decider(statut):
    def action(jeton, numero):
        if numero is None:
            return "Choisissez le numéro d'un signalement."
        _, err = appel("PATCH", f"/admin/signalements/{int(numero)}", jeton, {"statut": statut})
        return err or f"Signalement n° {int(numero)} : {statut}."
    return action


with gr.Blocks(title="SunuAlert · Administration") as demo:
    jeton = gr.State(None)
    gr.Markdown("# SunuAlert — Administration")

    with gr.Column() as ecran_connexion:
        telephone = gr.Textbox(label="Téléphone")
        mot_de_passe = gr.Textbox(label="Mot de passe", type="password")
        bouton = gr.Button("Se connecter", variant="primary")
        erreur = gr.Markdown()

    with gr.Column(visible=False) as ecran_admin:
        resume = gr.HTML()
        rafraichir = gr.Button("Actualiser")
        message = gr.Markdown()
        with gr.Tab("Demandes d'aide"):
            table_d = gr.Dataframe(headers=COL_DEMANDES, interactive=False, wrap=True)
            choix_d = gr.Dropdown([], value=None, label="Demande à clôturer (N°)")
            clore = gr.Button("Marquer traitée", variant="primary")
        with gr.Tab("Carte"):
            carte_demandes = gr.HTML()
        with gr.Tab("Signalements"):
            table_s = gr.Dataframe(headers=COL_SIGNALEMENTS, interactive=False, wrap=True)
            choix_s = gr.Dropdown([], value=None, label="Signalement (N°)")
            with gr.Row():
                valider = gr.Button("Valider", variant="primary")
                rejeter = gr.Button("Rejeter", variant="stop")

    listes = [table_d, choix_d, table_s, choix_s, carte_demandes, resume]
    sorties = [jeton, erreur, ecran_connexion, ecran_admin, mot_de_passe]
    bouton.click(connecter, [telephone, mot_de_passe], sorties).then(actualiser, jeton, listes)
    mot_de_passe.submit(connecter, [telephone, mot_de_passe], sorties).then(actualiser, jeton, listes)
    rafraichir.click(actualiser, jeton, listes)
    gr.Timer(15).tick(actualiser, jeton, listes)
    clore.click(traiter, [jeton, choix_d], message).then(actualiser, jeton, listes)
    valider.click(decider("valide"), [jeton, choix_s], message).then(actualiser, jeton, listes)
    rejeter.click(decider("rejete"), [jeton, choix_s], message).then(actualiser, jeton, listes)

if __name__ == "__main__":
    demo.launch(server_port=7861)