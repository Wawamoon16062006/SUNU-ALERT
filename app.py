"""SUNU ALERT · interface Gradio. API : uvicorn communication.main:app --port 8000, puis : python app.py"""
import html
import json
import sys
import zlib

import gradio as gr

from agent import (API, CLE_OK, MODELE, _lire, appel_api, chercher_zones, dernieres, enregistrer_signalement, marquer_notification_lue,
                   niveau, quartiers, repondre, signalements, synchroniser)

# Textes FR | EN | Wolof (wolof : traduction de travail, à faire relire par un locuteur natif)
_TXT = """
slogan|Anticiper aujourd'hui. Protéger demain.|Anticipate today. Protect tomorrow.|Waajal tay. Aar suba.
avert|Données simulées : ne remplace pas une alerte officielle.|Simulated data: not an official alert.|Xibaar yu ñuy defar la : du artu bu nga xam.
nav0|Vue générale|Overview|Gis-gis bu yaatu
nav1|Assistant IA|AI assistant|Ndimbal IA
nav2|Me localiser|Locate me|Wutal sama bérab
nav3|Carte des risques|Risk map|Kartu musiba yi
nav4|Alertes|Alerts|Artu yi
nav5|Notifications|Notifications|Artu yi ñu jot
nav6|Préférences|Preferences|Sa tànn yi
nav7|Signalements|Reports|Yëgle yi
loc|📍 ME LOCALISER|📍 LOCATE ME|📍 WUTAL SAMA BÉRAB
rayon|Rayon de recherche|Search radius|Dayo bi
k_zones|Zones disponibles|Available zones|Gox yu am
k_alertes|Quartiers en alerte|Neighborhoods on alert|Gox yu am artu
k_notifs|Notifications|Notifications|Artu yi ñu jot
k_nl|Non lues|Unread|Yu jàngagul
api_ko|Connexion à l'API impossible|Cannot reach the API|Mënuma jëm ci API bi
recent_a|Alertes récentes|Recent alerts|Artu yu mujj yi
recent_n|Dernières notifications|Latest notifications|Notifications yu mujj yi
rien|Rien à afficher pour le moment.|Nothing to show for now.|Amul dara leegi.
danger|DANGER|DANGER|MUSIBA
nonlue|NON LUE|UNREAD|JÀNGAGUL
lue|LUE|READ|JÀNG NA
verif|VÉRIFIÉ|VERIFIED|VÉRIFIÉ
nonverif|NON VÉRIFIÉ|UNVERIFIED|NON VÉRIFIÉ
seuil|seuil|threshold|seuil
simule|SIMULÉ|SIMULATED|ÑU DEFAR
reel|RÉEL|REAL|DËGG
approx|Position approximative (centre de commune)|Approximate position (commune center)|Bérab bu jege (digg gox bi)
you|Vous êtes ici|You are here|Fii nga nekk
km|à {d} km|{d} km away|{d} km ci sa wet
gps_wait|Cliquez sur « ME LOCALISER » : le navigateur demandera votre autorisation.|Click “LOCATE ME”: your browser will ask for permission.|Bësal « WUTAL SAMA BÉRAB » : navigateur bi dina la laaj ndigal.
gps_ok|Position obtenue avec votre autorisation.|Position obtained with your permission.|Bérab bi am na ak sa ndigal.
gps_denied|Autorisation GPS refusée : autorisez la localisation puis réessayez.|GPS permission denied: allow location and retry.|Ndigal GPS bi dafa tere : nangul ko te jéemaat.
gps_unavailable|Position indisponible (GPS éteint ou pas de signal).|Position unavailable (GPS off or no signal).|Bérab bi amul (GPS dafa tëj walla amul signal).
gps_timeout|Délai dépassé : position non obtenue à temps.|Timed out: position not obtained in time.|Waxtu bi jàll na : bérab bi amul.
gps_insecure|Géolocalisation impossible : HTTPS ou localhost requis.|Geolocation unavailable: HTTPS or localhost required.|Géolocalisation mënul : soxla HTTPS walla localhost.
no_zone|Aucun quartier surveillé dans ce rayon : essayez plus grand.|No monitored neighborhood in this radius: try larger.|Amul gox ci dayo bii : jéem dayo bu rëy.
scenario|Scénario simulé affiché|Simulated scenario shown|Scénario bi ñuy wone
p_visuel|Notifications visuelles|Visual notifications|Artu yu ñuy gis
p_son|Alertes sonores|Sound alerts|Artu yu ñuy dégg
p_infos|Informations à afficher|Information to display|Xibaar yi ñuy wone
i_zones|Zones surveillées|Monitored zones|Gox yi ñuy wottu
i_alertes|Alertes|Alerts|Artu yi
i_notifs|Notifications|Notifications|Artu yi ñu jot
i_proches|Quartiers proches (simulés)|Nearby neighborhoods (simulated)|Gox yu jege (ñu defar)
actu|🔄 Actualiser|🔄 Refresh|🔄 Yeesalal
lire|✅ Tout marquer comme lu|✅ Mark all as read|✅ Def ko yépp ñu jàng ko
marquer|Marquer comme lue|Mark as read|Def ko ñu jàng ko
choisir|Notification non lue|Unread notification|Artu bu jàngagul
efface|🗑 Effacer|🗑 Clear|🗑 Far
envoyer|Envoyer|Send|Yónnee
ph|Posez votre question sur les inondations…|Ask about floods…|Laaj sa laaj ci mbënn yi…
sig_zone|Quartier concerné|Neighborhood|Gox bi
sig_desc|Décrivez le problème (ex. rue inondée)|Describe the problem (e.g. flooded street)|Wax li xew (ex. mbedd mu fees ndox)
sig_btn|📝 Enregistrer le signalement|📝 Submit report|📝 Bind yëgle bi
s1|Quel est le niveau de risque à Jaxaay 1 ?|What is the risk level in Jaxaay 1?|Ban tolluwaay musiba la Jaxaay 1 am ?
s2|Quels sont les quartiers proches de ma position ?|Which neighborhoods are near me?|Ban gox yu jege sama bérab la am ?
s3|Quelles alertes sont disponibles ?|Which alerts are available?|Ban artu yu am la am ?
s4|Ai-je des notifications non lues ?|Do I have unread notifications?|Am naa artu yu jàngagul ?
s5|Comment prévenir les risques d'inondation ?|How to prevent flood risks?|Naka laa mën a aar sama bopp ci mbënn yi ?
n_Faible|Faible|Low|Tuuti
n_Moyen|Moyen|Medium|Diggu
n_Elevé|Elevé|High|Rëy
n_?|Inconnu|Unknown|Xamuñu
"""
T = {l: {} for l in ("fr", "en", "wo")}
for _ligne in _TXT.strip().splitlines():
    _k, *_v = _ligne.split("|")
    for _l, _x in zip(T, _v):
        T[_l][_k] = _x.strip()

ICO = ["📊", "🤖", "📍", "🗺️", "🚨", "🔔", "⚙️", "📝"]
COUL = {"Faible": "#22c55e", "Moyen": "#f59e0b", "Elevé": "#ef4444", "?": "#94a3b8"}
SCEN = ["zone_calme", "eau_proche_seuil", "pluie_moyenne", "pluie_extreme", "seuil_depasse"]
INFOS = ["zones", "alertes", "notifs", "proches"]
PREFS_DEF = [True, False, 5, INFOS, "eau_proche_seuil", "fr"]
nom_sc = lambda s: s.replace("_", " ")

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;800&display=swap');
:root,.dark{--body-background-fill:#070d1a;--block-background-fill:#0e182e;--block-border-color:#1e2c4d;--input-background-fill:#0a1224;--body-text-color:#e2e8f0;--block-label-text-color:#94a3b8;--border-color-primary:#1e2c4d;--background-fill-secondary:#0e182e;--color-accent:#22d3ee;--button-secondary-background-fill:#13203d;--button-secondary-text-color:#e2e8f0}
.gradio-container{font-family:'Plus Jakarta Sans',system-ui,sans-serif!important;max-width:1500px!important;background:radial-gradient(900px 500px at 5% -5%,#0e749088,transparent),radial-gradient(900px 600px at 100% 0,#4c1d95aa,transparent),#070d1a!important}
footer,.cache{display:none!important}
.side{background:#0c1426d9;backdrop-filter:blur(16px);border:1px solid #1e2c4d;border-radius:24px;padding:18px!important;position:sticky;top:12px}
.logo{font-size:1.45rem;font-weight:800;color:#fff}.logo span{color:#22d3ee}
.navbtn{justify-content:flex-start!important;border-radius:14px!important;background:transparent!important;border:0!important;color:#94a3b8!important;font-weight:600!important;transition:.2s}
.navbtn:hover{background:#16233f!important;color:#fff!important;transform:translateX(5px)}.navbtn.primary{background:linear-gradient(120deg,#0891b2,#2563eb)!important;color:#fff!important;box-shadow:0 10px 28px #0891b266}
.top{display:flex;gap:16px;align-items:center;justify-content:space-between;flex-wrap:wrap;padding:26px 30px;border-radius:26px;color:#fff;background:linear-gradient(120deg,#0e7490,#1d4ed8 55%,#6d28d9);box-shadow:0 22px 60px #1d4ed855;animation:in .6s}
.top h1{margin:0;font-size:2.2rem;font-weight:800}.top p{margin:4px 0 0}.warn{background:#0b122099;border:1px solid #fff3;border-radius:16px;padding:10px 14px;font-size:.84rem;max-width:380px}
.sh h2{color:#f8fafc;margin:8px 0 12px;font-weight:800}.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px}
.kpi,.card{background:linear-gradient(160deg,#152445,#0d1730);border:1px solid #1e2c4d;border-radius:20px;color:#e2e8f0;transition:.25s;animation:in .5s}
.kpi{padding:18px;border-top:3px solid #22d3ee}.kpi:hover,.card:hover{transform:translateY(-4px);border-color:#22d3ee88;box-shadow:0 16px 40px #0891b233}
.kpi em{font-style:normal;font-size:1.5rem}.kpi b{display:block;font-size:2.1rem;font-weight:800;background:linear-gradient(90deg,#67e8f9,#a5b4fc);-webkit-background-clip:text;color:transparent}.kpi span{font-size:.84rem;color:#94a3b8}
.card{margin:9px 0;padding:14px 16px;border-left:6px solid var(--c)}.card p{margin:6px 0}.card small{color:#94a3b8;display:block}.lue{opacity:.55}
.tag{float:right;padding:3px 11px;border-radius:99px;font-size:.7rem;font-weight:800;color:#0b1220;background:var(--c)}
.b{padding:1px 9px;border-radius:99px;font-size:.68rem;font-weight:700;border:1px solid #f59e0b;color:#fbbf24}.b.real{border-color:#22c55e;color:#4ade80}
.chip{display:inline-block;margin:4px 5px 0 0;padding:2px 10px;border-radius:99px;font-size:.73rem;border:1px solid var(--c);color:var(--c)}
.bar{height:8px;border-radius:9px;background:#1e293b;overflow:hidden}.bar i{display:block;height:100%;background:linear-gradient(90deg,#22d3ee,#f59e0b,#ef4444)}
.titre{color:#f1f5f9;font-weight:800;margin:10px 0 2px}.legende{color:#cbd5e1;font-size:.8rem;margin-top:8px}.legende span{margin-right:12px}
.panel{background:#0e182e;border:1px solid #1e2c4d;border-radius:20px;padding:16px!important}
.bigloc{min-height:62px!important;font-size:1.2rem!important;font-weight:800!important;border-radius:18px!important;border:0!important;background:linear-gradient(120deg,#06b6d4,#2563eb,#7c3aed)!important;color:#fff!important;animation:pulse 2.4s infinite}
.sug{border-radius:99px!important;border:1px solid #22d3ee55!important;color:#a5f3fc!important}
.toast{position:fixed;right:22px;top:22px;z-index:9999;padding:14px 20px;border-radius:16px;color:#fff;font-weight:700;background:linear-gradient(120deg,#0891b2,#2563eb);animation:in .4s}
@keyframes in{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}@keyframes pulse{0%{box-shadow:0 0 0 0 #22d3ee88}70%{box-shadow:0 0 0 18px #22d3ee00}}
@media(max-width:900px){.side{position:static}.top h1{font-size:1.6rem}}
"""

esc = lambda x: "—" if x is None else html.escape(str(x))
dt = lambda ts: esc(str(ts)[:16].replace("T", " "))
badge = lambda x, t: f"<span class='b {'real' if x.get('source') == 'real' else ''}'>{t['reel'] if x.get('source') == 'real' else t['simule']}</span>"
card = lambda c, tag, titre, sous="", corps="", pied="", cl="": (
    f"<div class='card {cl}' style='--c:{c}'><span class=tag>{tag}</span><b>{esc(titre)}</b> <small>{sous}</small>{corps}<small>{pied}</small></div>")
err_card = lambda t, e: card("#ef4444", "⚠️", t["api_ko"], "", f"<p>{esc(e)}</p>", cl="err")
user_pt = lambda lat, lon, t: [lat, lon, "#38bdf8", f"<b>{t['you']}</b>", "u"]

# ---------------------------------- Carte -----------------------------------
PAGE = """<style>.leaflet-tile-pane{filter:invert(1) hue-rotate(180deg) brightness(.95) contrast(.9)}.leaflet-container{background:#0b1220}
.pl{width:22px;height:22px;border-radius:50%;background:var(--c);border:3px solid #fff;animation:pl 1.6s infinite}@keyframes pl{0%{box-shadow:0 0 0 0 var(--c)}100%{box-shadow:0 0 0 26px transparent}}</style>
<link rel=stylesheet href=https://unpkg.com/leaflet@1.9.4/dist/leaflet.css><script src=https://unpkg.com/leaflet@1.9.4/dist/leaflet.js></script>
<body style=margin:0><div id=m style=height:100vh></div><script>
var m=L.map('m').setView([14.5,-14.5],7),P=__PTS__;L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:18,attribution:'© OpenStreetMap'}).addTo(m);
P.forEach(p=>{var k=p[4]=='a'||p[4]=='u',o=k?L.marker([p[0],p[1]],{icon:L.divIcon({className:'',html:'<div class="pl" style="--c:'+p[2]+'"></div>',iconSize:[22,22]})})
:L.circleMarker([p[0],p[1]],{radius:9,color:'#0b1220',weight:1.5,fillColor:p[2],fillOpacity:.9});o.addTo(m).bindPopup(p[3])});
if(P.length)m.fitBounds(P.map(p=>[p[0],p[1]]),{maxZoom:12,padding:[30,30]});</script>"""


def pt(zid, lat, lon, couleur, genre, titre, *lignes):
    """Point de carte (genre : z zone, p proche, a alerte). Les quartiers d'une commune partagent ses coordonnées : léger décalage."""
    h = zlib.crc32(str(zid).encode())
    return [lat + ((h % 100) - 50) * 6e-4, lon + (((h // 100) % 100) - 50) * 6e-4, couleur, f"<b>{esc(titre)}</b><br>" + "<br>".join(map(str, lignes)), genre]


def carte(pts, t, haut=440):
    leg = "".join(f"<span style='color:{COUL[k]}'>● {t['n_' + k]}</span>" for k in ("Faible", "Moyen", "Elevé"))
    return (f'<iframe srcdoc="{html.escape(PAGE.replace("__PTS__", json.dumps(pts)), quote=True)}" style="width:100%;height:{haut}px;border:0;border-radius:22px"></iframe>'
            f"<div class=legende>{leg}<span style='color:#ef4444'>◉ {t['danger']}</span><span style='color:#38bdf8'>◉ {t['you']}</span><span>· {t['approx']}</span></div>")


def pts_proches(zs, s, t):
    out = []
    for z in zs:
        sc = z["scenarios"].get(s)
        n = niveau(sc["water_level_cm"], sc["alerte_level_cm"], sc["precipitation_mm"])[0] if sc else "?"
        info = f"💧 {sc['water_level_cm']} cm / {t['seuil']} {sc['alerte_level_cm']} cm · 🌧 {sc['precipitation_mm']} mm" if sc else ""
        out.append(pt(z["zone_id"], z["latitude"], z["longitude"], COUL[n], "p", z["quartier"], f"{esc(z['commune'])}, {esc(z['region'])}",
                      t["km"].format(d=z["distance_km"]), f"{t['n_' + n]} · {nom_sc(s)}", info, f"{t['simule']} · {t['approx']}"))
    return out


# ---------------------------- Données et rendu HTML --------------------------
def liste(items, t, notif=False):
    """Cartes HTML d'alertes, ou de notifications si notif=True."""
    out = []
    for x in items:
        e, s = x.get("water_level_cm"), x.get("alerte_level_cm")
        corps = (f"<p>{esc(x['message'])}</p>" if notif else
                 f"<div class=bar><i style='width:{min(100, round(100 * e / s)) if e is not None and s else 0}%'></i></div><p>💧 {esc(e)} cm / {t['seuil']} {esc(s)} cm</p>")
        tag, c = (t["lue" if x["read"] else "nonlue"], "#64748b" if x["read"] else "#ef4444") if notif else (t["danger"], "#ef4444")
        out.append(card(c, tag, x["quartier"] or x["zone_id"], f"{esc(x.get('commune'))} · {esc(x.get('region'))}", corps,
                        f"{dt(x['timestamp'])} · {badge(x, t)}", "lue" if notif and x["read"] else ""))
    return "".join(out) or card("#38bdf8", "—", t["rien"])


def liste_sig(zid, l):
    t = T[l]
    rs, err = signalements(zid) if zid else ([], None)
    ok = lambda r: r["verification_status"] == "verified"
    return err_card(t, err) if err else "".join(
        card("#22c55e" if ok(r) else "#f59e0b", t["verif" if ok(r) else "nonverif"], r["zone_id"], "", f"<p>{esc(r['description'])}</p>",
             f"{dt(r['timestamp'])} · {badge(r, t)}") for r in rs[:20]) or card("#38bdf8", "—", t["rien"])


def charger_quartiers():
    try:
        return gr.update(choices=quartiers())
    except Exception:  # fichier illisible : on garde la saisie libre
        return gr.update()


def signaler(zid, desc, l):
    msg = enregistrer_signalement(zid, desc) if zid else "Erreur : choisissez un quartier."
    (gr.Warning if msg.startswith("Erreur") else gr.Info)(msg)
    return (desc if msg.startswith("Erreur") else ""), liste_sig(zid, l)


def maj_tout(l, s, infos, lat, lon, zs):
    t = T[l]
    synchroniser()  # renvoie à l'API les signalements sauvegardés qu'elle aurait perdus
    (z, e1), (a, e2), (n, e3) = (appel_api("GET", p) for p in ("/zones", "/alerts", "/notifications"))
    zones, da, notifs = (z or {}).get("zones", []), dernieres((a or {}).get("alerts", [])), ((n or {}).get("notifications", []))[::-1]
    kpi = lambda ico, v, ok, lab: f"<div class=kpi><em>{ico}</em><b>{v if ok else '—'}</b><span>{lab}</span></div>"
    kpis = (err_card(t, e1 or e2 or e3) if e1 or e2 or e3 else "") + "<div class=kpis>" + kpi("🗺️", len(zones), z, t["k_zones"]) + kpi(
        "🚨", len(da), a, t["k_alertes"]) + kpi("🔔", len(notifs), n, t["k_notifs"]) + kpi("📬", (n or {}).get("unread"), n, t["k_nl"]) + "</div>"
    pts = []
    for q in zones if "zones" in infos else []:
        if q.get("latitude") is not None:
            nv = niveau(q["latest_water_level_cm"], q["alerte_level_cm"], q["precipitation_mm"])[0] if q.get("alerte_level_cm") else "?"
            pts.append(pt(q["zone_id"], q["latitude"], q["longitude"], COUL[nv], "z", q["quartier"] or q["zone_id"], f"{esc(q['commune'])}, {esc(q['region'])}",
                          t["n_" + nv], f"💧 {q['latest_water_level_cm']} cm / {t['seuil']} {q['alerte_level_cm']} cm", t["approx"]))
    pts += pts_proches(zs, s, t) if "proches" in infos else []
    for q in da if "alertes" in infos else []:
        if q.get("latitude") is not None:
            pts.append(pt(q["zone_id"], q["latitude"], q["longitude"], "#ef4444", "a", "🚨 " + str(q["quartier"]), f"{esc(q['commune'])}, {esc(q['region'])}",
                          f"💧 {q['water_level_cm']} cm / {t['seuil']} {q['alerte_level_cm']} cm", dt(q["timestamp"]), badge(q, t)))
    pts += [user_pt(lat, lon, t)] if lat is not None and lon is not None else []
    titre = lambda k: f"<div class=titre>{t[k]}</div>"
    choix = [(f"{x['quartier'] or x['zone_id']} · {str(x['timestamp'])[:16]}", x["notification_id"]) for x in notifs if not x["read"]]
    return (kpis, carte(pts, t), titre("recent_a") + liste(da[:4], t) if "alertes" in infos else "",
            titre("recent_n") + liste(notifs[:4], t, True) if "notifs" in infos else "", carte(pts, t, 580), liste(da[:40], t),
            liste(notifs[:60], t, True), gr.update(choices=choix, value=None), (n or {}).get("unread"))


def localiser(lat, lon, statut, rayon, s, l):
    t = T[l]
    if not statut:  # rien n'a été demandé
        return gr.update(), gr.update(), gr.update()
    if statut != "ok" or lat is None or lon is None:
        return card("#f59e0b", "GPS", t.get("gps_" + statut, t["gps_unavailable"]), cl="err"), [], carte([], t)
    zones, err = chercher_zones(lat, lon, rayon)
    ok = card("#22c55e", "GPS", t["gps_ok"], f"{lat:.4f}, {lon:.4f} · {rayon} km")
    if err or not zones:
        return ok + (err_card(t, err) if err else card("#38bdf8", "0", t["no_zone"])), [], carte([user_pt(lat, lon, t)], t)
    cartes = []
    for z in zones:
        niv = {k: niveau(v["water_level_cm"], v["alerte_level_cm"], v["precipitation_mm"])[0] for k, v in z["scenarios"].items()}
        n0 = niv.get(s, "?")
        chips = "".join(f"<span class=chip style='--c:{COUL[v]}'>{nom_sc(k)} : {t['n_' + v]}</span>" for k, v in niv.items())
        cartes.append(card(COUL[n0], t["n_" + n0], z["quartier"], f"{esc(z['commune'])} · {esc(z['region'])} · {t['km'].format(d=z['distance_km'])}",
                           f"<p>{chips}</p>", f"{t['simule']} · {t['approx']}"))
    return ok + "".join(cartes), zones, carte(pts_proches(zones, s, t) + [user_pt(lat, lon, t)], t)


# ----------------------------------- Chat ------------------------------------
def texte(c):
    return c if isinstance(c, str) else " ".join(map(texte, c)) if isinstance(c, list) else c.get("text", "") if isinstance(c, dict) else str(c)


def envoyer(message, hist, lat, lon, rayon, l):
    message, hist = texte(message).strip(), hist or []
    if not message:
        return hist, ""
    passe = [{"role": m["role"], "content": texte(m["content"]).split("\n\n_🔧")[0]} for m in hist if m.get("role") in ("user", "assistant")]
    gps = f"\n[Position GPS du navigateur (autorisée) : {lat}, {lon} ; rayon préféré : {rayon} km]" if lat is not None and lon is not None else ""
    rep, utilises = repondre(message + gps, passe, langue=l)
    rep += f"\n\n_🔧 {', '.join(dict.fromkeys(utilises))}_" if utilises else ""
    return hist + [{"role": "user", "content": message}, {"role": "assistant", "content": rep}], ""


def marquer(nid):
    msg = marquer_notification_lue(nid) if nid else "Erreur : choisissez une notification."
    (gr.Warning if msg.startswith("Erreur") else gr.Info)(msg)


def marquer_tout():
    for x in (appel_api("GET", "/notifications")[0] or {}).get("notifications", []):
        if not x["read"]:
            marquer_notification_lue(x["notification_id"])


# ------------------------------ JavaScript navigateur ------------------------
GPS_JS = """() => new Promise(r => {
  if (!window.isSecureContext || !navigator.geolocation) return r([null, null, 'insecure']);
  navigator.geolocation.getCurrentPosition(p => r([p.coords.latitude, p.coords.longitude, 'ok']),
    e => r([null, null, ['', 'denied', 'unavailable', 'timeout'][e.code] || 'unavailable']), {enableHighAccuracy: true, timeout: 10000, maximumAge: 0});
})"""
SAVE_JS = "(...a) => { try { localStorage.setItem('sunu_prefs', JSON.stringify(a)); } catch (e) {} }"
LOAD_JS = ("() => { document.body.classList.add('dark'); try { const p = JSON.parse(localStorage.getItem('sunu_prefs'));"
           f" if (Array.isArray(p) && p.length == {len(PREFS_DEF)}) return p; }} catch (e) {{}} return {json.dumps(PREFS_DEF)}; }}")
ALERT_JS = """(n, son, vis) => {
  const prev = window._sunuN; if (n == null) return; window._sunuN = n; if (prev === undefined || n <= prev) return;
  if (vis) { const d = document.createElement('div'); d.className = 'toast'; d.textContent = '🔔 +' + (n - prev); document.body.appendChild(d); setTimeout(() => d.remove(), 5000); }
  if (son) { try { const c = new (window.AudioContext || window.webkitAudioContext)(), o = c.createOscillator(); o.connect(c.destination); o.frequency.value = 880; o.start(); setTimeout(() => { o.stop(); c.close(); }, 400); } catch (e) {} }
}"""

# ---------------------------------- Interface ---------------------------------
REG = []  # (composant, fonction langue → mise à jour) : traduit toute l'interface d'un coup


def reg(comp, fn):
    REG.append((comp, fn))
    return comp


lab = lambda comp, k: reg(comp, lambda l: gr.update(label=T[l][k]))
val = lambda comp, k: reg(comp, lambda l: gr.update(value=T[l][k]))
nav_txt = lambda i, l: f"{ICO[i]}  {T[l]['nav' + str(i)]}"
banniere = lambda l: (f"<style>{CSS}</style><div class=top><div><h1>🌊 SUNU ALERT</h1><p>{T[l]['slogan']}</p></div>"
                      f"<div class=warn>⚠️ {T[l]['avert']}<br><small>{MODELE}{'' if CLE_OK else ' · 🔑 GROQ_API_KEY ?'}</small></div></div>")
aller = lambda i: [gr.update(visible=j == i) for j in range(len(ICO))] + [gr.update(variant="primary" if j == i else "secondary") for j in range(len(ICO))]


def section(i):
    col = gr.Column(visible=i == 0)
    with col:
        reg(gr.HTML(f"<div class=sh><h2>{nav_txt(i, 'fr')}</h2></div>"), lambda l: gr.update(value=f"<div class=sh><h2>{nav_txt(i, l)}</h2></div>"))
    return col


with gr.Blocks(title="SUNU ALERT") as demo:
    with gr.Row(equal_height=False):
        with gr.Column(scale=1, min_width=240, elem_classes="side"):
            gr.HTML("<div class=logo>🌊 SUNU <span>ALERT</span></div>")
            lang = gr.Radio([("Français 🇫🇷", "fr"), ("English 🇬🇧", "en"), ("Wolof 🇸🇳", "wo")], value="fr", label="🌍 Langue · Language · Làkk")
            nav = [reg(gr.Button(nav_txt(i, "fr"), elem_classes="navbtn", variant="primary" if i == 0 else "secondary"),
                       lambda l, i=i: gr.update(value=nav_txt(i, l))) for i in range(len(ICO))]
            actu = val(gr.Button(T["fr"]["actu"]), "actu")
        with gr.Column(scale=5):
            reg(gr.HTML(banniere("fr")), lambda l: gr.update(value=banniere(l)))
            with section(0) as s0:  # Vue générale
                kpis = gr.HTML()
                with gr.Row():
                    carte_vue = gr.HTML()
                    with gr.Column():
                        vue_a, vue_n = gr.HTML(), gr.HTML()
                with gr.Row():
                    vite = [reg(gr.Button(nav_txt(i, "fr"), variant="primary"), lambda l, i=i: gr.update(value=nav_txt(i, l))) for i in (1, 7)]
            with section(1) as s1:  # Assistant IA
                try:
                    bot = gr.Chatbot(type="messages", height=480)
                except TypeError:  # Gradio 6 : « messages » est le seul format
                    bot = gr.Chatbot(height=480)
                with gr.Row():
                    sugg = [val(gr.Button(T["fr"][f"s{i}"], size="sm", elem_classes="sug"), f"s{i}") for i in range(1, 6)]
                with gr.Row():
                    msg = reg(gr.Textbox(placeholder=T["fr"]["ph"], show_label=False, scale=6), lambda l: gr.update(placeholder=T[l]["ph"]))
                    envoi, efface = val(gr.Button(T["fr"]["envoyer"], variant="primary"), "envoyer"), val(gr.Button(T["fr"]["efface"]), "efface")
            with section(2) as s2:  # Me localiser
                loc = val(gr.Button(T["fr"]["loc"], elem_classes="bigloc"), "loc")
                with gr.Row():
                    lat, lon = gr.Number(label="Latitude", interactive=False, precision=5), gr.Number(label="Longitude", interactive=False, precision=5)
                    rayon = lab(gr.Radio([(f"{k} km", k) for k in (2, 5, 10, 20)], value=5, label=T["fr"]["rayon"]), "rayon")
                statut = gr.Textbox(elem_classes="cache")
                loc_res, carte_loc = gr.HTML(card("#38bdf8", "GPS", T["fr"]["gps_wait"])), gr.HTML()
            with section(3) as s3:  # Carte des risques
                carte_risques = gr.HTML()
            with section(4) as s4:  # Alertes
                html_a = gr.HTML()
            with section(5) as s5:  # Notifications
                with gr.Row():
                    dd = lab(gr.Dropdown([], label=T["fr"]["choisir"], scale=3), "choisir")
                    btn_m, btn_t = val(gr.Button(T["fr"]["marquer"], variant="primary"), "marquer"), val(gr.Button(T["fr"]["lire"]), "lire")
                html_n = gr.HTML()
            with section(6) as s6:  # Préférences (enregistrées dans le navigateur)
                p_visuel, p_son = lab(gr.Checkbox(True, label=T["fr"]["p_visuel"]), "p_visuel"), lab(gr.Checkbox(False, label=T["fr"]["p_son"]), "p_son")
                p_infos = reg(gr.CheckboxGroup([(T["fr"]["i_" + k], k) for k in INFOS], value=INFOS, label=T["fr"]["p_infos"]),
                              lambda l: gr.update(label=T[l]["p_infos"], choices=[(T[l]["i_" + k], k) for k in INFOS]))
                p_scen = reg(gr.Dropdown([(nom_sc(k), k) for k in SCEN], value="eau_proche_seuil", label=T["fr"]["scenario"]), lambda l: gr.update(label=T[l]["scenario"]))
            with section(7) as s7:  # Signalements
                with gr.Row(equal_height=False):
                    with gr.Column(scale=2, elem_classes="panel"):
                        dd_sig = lab(gr.Dropdown([], label=T["fr"]["sig_zone"], allow_custom_value=True, filterable=True), "sig_zone")
                        desc = lab(gr.Textbox(label=T["fr"]["sig_desc"], lines=4), "sig_desc")
                        btn_sig = val(gr.Button(T["fr"]["sig_btn"], variant="primary", elem_classes="bigloc"), "sig_btn")
                    html_sig = gr.HTML(scale=3)
    zs, n_nl = gr.State([]), gr.Number(elem_classes="cache")

    # Branchements
    secs = [s0, s1, s2, s3, s4, s5, s6, s7]
    for i, b in enumerate(nav):
        b.click(lambda i=i: aller(i), None, secs + nav)
    for b, i in zip(vite, (1, 7)):
        b.click(lambda i=i: aller(i), None, secs + nav)
    ins, outs = [lang, p_scen, p_infos, lat, lon, zs], [kpis, carte_vue, vue_a, vue_n, carte_risques, html_a, html_n, dd, n_nl]
    locins, locouts = [lat, lon, statut, rayon, p_scen, lang], [loc_res, zs, carte_loc]
    PREFS = [p_visuel, p_son, rayon, p_infos, p_scen, lang]

    def rafraichir(evt):  # chaque événement met à jour le tableau de bord, puis déclenche l'alerte visuelle ou sonore
        evt.then(maj_tout, ins, outs).then(None, [n_nl, p_son, p_visuel], None, js=ALERT_JS)

    rafraichir(demo.load(None, None, PREFS, js=LOAD_JS))
    rafraichir(gr.Timer(30).tick(lambda: None))
    rafraichir(actu.click(lambda: None))
    rafraichir(loc.click(None, None, [lat, lon, statut], js=GPS_JS).then(localiser, locins, locouts))
    rafraichir(lang.change(lambda l: [f(l) for _, f in REG], lang, [c for c, _ in REG]).then(localiser, locins, locouts))
    for c in (rayon, p_scen):
        rafraichir(c.change(localiser, locins, locouts))
    rafraichir(p_infos.change(lambda: None))
    for c in PREFS:
        c.change(None, PREFS, None, js=SAVE_JS)
    rafraichir(btn_m.click(marquer, dd, None))
    rafraichir(btn_t.click(marquer_tout, None, None))
    btn_sig.click(signaler, [dd_sig, desc, lang], [desc, html_sig])
    dd_sig.change(liste_sig, [dd_sig, lang], html_sig)
    demo.load(charger_quartiers, None, dd_sig)
    dd_sig.focus(charger_quartiers, None, dd_sig)
    chat = [msg, bot, lat, lon, rayon, lang]
    msg.submit(envoyer, chat, [bot, msg])
    envoi.click(envoyer, chat, [bot, msg])
    efface.click(lambda: [], None, bot)
    for b in sugg:
        b.click(envoyer, [b] + chat[1:], [bot, msg])

if __name__ == "__main__":
    demo.launch(share="google.colab" in sys.modules)