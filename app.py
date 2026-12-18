"""SunuAlert · interface Gradio. Lancer : python app.py (l'API FastAPI est démarrée automatiquement)."""
import html
import json
import sys
import zlib

import gradio as gr

from agent import (API, SCEN, _lire, appel_api, chercher_zones, dataset, demarrer_api, dernieres, enregistrer_signalement,
                   marquer_notification_lue, niveau, quartiers, repondre, signalements, situation)

# Textes FR | EN | Wolof (wolof : traduction de travail, à faire relire par un locuteur natif)
_TXT = """
badge|Mode Démo • Données simulées|Demo mode • Simulated data|Mode démo • Xibaar yu ñu defar
slogan|Anticiper aujourd'hui. Protéger demain.|Anticipate today. Protect tomorrow.|Waajal tay. Aar suba.
start|Découvrez instantanément s'il existe un risque d'inondation dans votre quartier au Sénégal.|Instantly find out if there is a flood risk in your neighborhood in Senegal.|Xool ci kaw ndax mbënn mi mën na dugg ci sa gox ci Senegaal.
geoloc|📍 Me géolocaliser|📍 Locate me|📍 Wutal sama bérab
manuel|Choisir un quartier manuellement|Choose a neighborhood manually|Tànn sa gox ci loxo
q|Risque d'inondation dans votre quartier ?|Flood risk in your neighborhood?|Mbënn mi mën na dugg ci sa gox ?
oui|OUI|YES|WAAW
vig|VIGILANCE|CAUTION|ARTU
non|NON|NO|DEET
niv|Niveau d'alerte|Alert level|Tolluwaay artu
adv_Elevé|Alerte élevée : évitez les zones de cuvettes, surélevez vos biens et surveillez les canaux.|High alert: avoid low-lying areas, raise your belongings and watch the canals.|Artu bu rëy : moytul gox yi ndox di dajeek, yékkati sa yëf yi.
adv_Moyen|Vigilance : surveillez le niveau d'eau et préparez-vous.|Caution: monitor the water level and get ready.|Artu : xool ndox mi te waajal.
adv_Faible|Situation calme : pas de danger immédiat, restez informé.|Calm: no immediate danger, stay informed.|Dal na : amul musiba leegi, toppal xibaar yi.
geo|Géolocalisé|Located|Gisees na
sim|Scénario simulé|Simulated scenario|Scénario bu ñu defar
live|Mesure de l'API|API measurement|Njëg bu API
c1|Niveau de risque|Risk level|Tolluwaay musiba
c2|Pluviométrie|Rainfall|Taw
c3|Niveau d'eau / seuil|Water level / threshold|Ndox / seuil
c4|Signalements citoyens|Citizen reports|Yëgle yu way-dëkk
fort|Fortes pluies|Heavy rain|Taw bu tar
seuil|seuil|threshold|seuil
carte_t|Carte interactive|Interactive map|Kart bu dox
courbe_t|Niveau d'eau et seuil critique|Water level and critical threshold|Ndox ak seuil bi
approx|positions approximatives|approximate positions|bérab yu jege
cit|Citoyen|Citizen|Way-dëkk
al_t|Alertes|Alerts|Artu yi
no_t|Notifications|Notifications|Artu yi ñu jot
sg_t|Signalements|Reports|Yëgle yi
rien|Rien à afficher pour le moment.|Nothing to show for now.|Amul dara leegi.
api_ko|Connexion à l'API impossible|Cannot reach the API|Mënuma jëm ci API bi
danger|DANGER|DANGER|MUSIBA
nonlue|NON LUE|UNREAD|JÀNGAGUL
lue|LUE|READ|JÀNG NA
verif|VÉRIFIÉ|VERIFIED|VÉRIFIÉ
nonverif|NON VÉRIFIÉ|UNVERIFIED|NON VÉRIFIÉ
simule|SIMULÉ|SIMULATED|ÑU DEFAR
reel|RÉEL|REAL|DËGG
gps_denied|Autorisation GPS refusée : autorisez la localisation ou choisissez un quartier.|GPS permission denied: allow location or choose a neighborhood.|Ndigal GPS bi dafa tere : nangul ko walla tànn gox.
gps_unavailable|Position indisponible (GPS éteint ou pas de signal).|Position unavailable (GPS off or no signal).|Bérab bi amul (GPS dafa tëj walla amul signal).
gps_timeout|Délai dépassé : position non obtenue à temps.|Timed out: position not obtained in time.|Waxtu bi jàll na : bérab bi amul.
gps_insecure|Géolocalisation impossible : HTTPS ou localhost requis.|Geolocation unavailable: HTTPS or localhost required.|Géolocalisation mënul : soxla HTTPS walla localhost.
no_zone|Aucun quartier surveillé à proximité : choisissez-en un.|No monitored neighborhood nearby: choose one.|Amul gox ci wet gi : tànn benn.
signaler|⚠ Signaler|⚠ Report|⚠ Yëgle
sig_t|Signaler un problème dans ce quartier|Report a problem in this neighborhood|Yëgle jafe-jafe ci gox bii
sig_ph|Décrivez ce que vous voyez (ex. rue inondée)…|Describe what you see (e.g. flooded street)…|Wax li nga gis…
sig_ok|Enregistrer|Submit|Bind
annuler|Annuler|Cancel|Bàyyi
zone|Quartier|Neighborhood|Gox
hello|Bonjour ! Je suis Sunu. Posez-moi vos questions sur le risque d'inondation, la pluie ou les consignes de sécurité.|Hello! I am Sunu. Ask me about flood risk, rain or safety advice.|Salaam ! Man mooy Sunu. Laaj ma ci musiba, taw walla ndigal.
en_ligne|En ligne • Assistant IA|Online • AI assistant|Ci ligne • Ndimbal IA
ph|Posez une question à Sunu…|Ask Sunu…|Laaj Sunu…
q1|Risque ici ?|Risk here?|Musiba fii ?
q2|Pluie ?|Rain?|Taw ?
q3|Conseils|Tips|Ndigal
q1m|Quel est le risque d'inondation ici ?|What is the flood risk here?|Ban tolluwaay musiba la fii am ?
q2m|Quelle est la pluviométrie ici ?|What is the rainfall here?|Ñaata taw la fii am ?
q3m|Quels conseils pour me protéger des inondations ?|What advice to protect myself from floods?|Naka laa mën a aar sama bopp ci mbënn yi ?
theme|🌙 Mode clair / sombre|🌙 Light / dark mode|🌙 Mode leer / ñuul
prefs|⚙️ Préférences|⚙️ Preferences|⚙️ Sa tànn yi
p_visuel|Notifications visuelles|Visual notifications|Artu yu ñuy gis
p_son|Alertes sonores|Sound alerts|Artu yu ñuy dégg
scenario|Scénario simulé affiché|Simulated scenario shown|Scénario bi ñuy wone
lire|✅ Tout marquer comme lu|✅ Mark all as read|✅ Def ko yépp ñu jàng ko
marquer|Marquer comme lue|Mark as read|Def ko ñu jàng ko
choisir|Notification non lue|Unread notification|Artu bu jàngagul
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

COUL = {"Faible": "#22c55e", "Moyen": "#f59e0b", "Elevé": "#ef4444", "?": "#94a3b8"}
PREFS_DEF = [True, False, "eau_proche_seuil", "fr"]
nom_sc = lambda s: str(s).replace("_", " ")

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;800&display=swap');
.gradio-container{--bg:#eef5fb;--card:#fff;--tx:#0f172a;--mut:#64748b;--bd:#e2e8f0;--ac:#0284c7;--body-background-fill:var(--bg);--block-background-fill:var(--card);--body-text-color:var(--tx);
--block-border-color:var(--bd);--input-background-fill:var(--card);--block-label-text-color:var(--mut);--background-fill-secondary:var(--card);--button-secondary-background-fill:var(--card);
--button-secondary-text-color:var(--tx);--button-primary-background-fill:var(--ac);--button-primary-background-fill-hover:#0369a1;--button-primary-text-color:#fff;--color-accent:var(--ac)}
.dark .gradio-container{--bg:#070d1a;--card:#0e182e;--tx:#e2e8f0;--mut:#94a3b8;--bd:#1e2c4d}
.gradio-container{font-family:'Plus Jakarta Sans',system-ui,sans-serif!important;max-width:1400px!important;background:var(--bg)!important}footer,.cache{display:none!important}
.head,.panel{background:var(--card);border:1px solid var(--bd);border-radius:24px;padding:14px 20px!important;align-items:center;box-shadow:0 8px 30px #0284c70f}
.brand{font-size:1.7rem;font-weight:800;color:var(--tx)}.pill{display:inline-block;margin-left:8px;padding:3px 12px;border-radius:99px;font-size:.74rem;font-weight:600;color:var(--ac);background:#0284c71a;border:1px solid #0284c733}
.head .block{border:0!important;box-shadow:none!important;background:transparent!important;padding:0!important}.head{flex-wrap:nowrap!important;gap:12px!important}
.seg{background:var(--bg)!important;border-radius:99px!important;padding:4px!important;flex:none!important;min-width:0!important}.seg .wrap{flex-wrap:nowrap!important;gap:2px!important}
.seg input{display:none!important}.seg label{border-radius:99px!important;font-weight:800;padding:6px 14px!important;border:0!important;background:transparent!important;color:var(--mut)!important}
.sigbtn{border-radius:16px!important;color:#dc2626!important;background:#fef2f2!important;border:1px solid #fecaca!important;font-weight:700!important}
.rbtn{border-radius:14px!important;background:var(--bg)!important;border:1px solid var(--bd)!important}.seg label.selected{background:var(--card)!important;color:var(--ac)!important;box-shadow:0 2px 8px #0002}
.banner{display:flex;gap:18px;align-items:center;padding:22px 26px;border-radius:26px;border:1px solid var(--c);background:repeating-linear-gradient(-12deg,transparent 0 20px,color-mix(in srgb,var(--c) 14%,transparent) 20px 22px),color-mix(in srgb,var(--c) 7%,var(--card));animation:in .5s}
.banner .ico{font-size:2.2rem;padding:14px;border-radius:18px;background:color-mix(in srgb,var(--c) 18%,transparent)}.banner small{color:var(--mut);font-weight:700;letter-spacing:.5px}
.banner h2{margin:2px 0;font-size:2.1rem;color:var(--tx)}.banner h2 b{color:var(--c)}.grow{flex:1}.lvl{text-align:right;color:var(--mut);font-size:.8rem;font-weight:700}
.lvl b{display:inline-block;margin-left:8px;padding:12px 22px;border-radius:18px;font-size:1.7rem;color:#fff;background:var(--c)}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px}
.sc,.card{background:var(--card);border:1px solid var(--bd);border-radius:22px;color:var(--tx);transition:.25s;animation:in .5s}.sc{padding:18px 22px}
.sc:hover,.card:hover{transform:translateY(-3px);box-shadow:0 14px 34px #0284c71f}.sc small{color:var(--mut);font-weight:700;letter-spacing:.5px;text-transform:uppercase}
.sc b small{text-transform:none;font-size:1rem;color:var(--mut)}.sc b{display:block;font-size:2.4rem;font-weight:800;margin:4px 0}.sc span{color:var(--mut);font-size:.88rem}.sc .r{display:flex;justify-content:space-between;align-items:center}
.card{margin:9px 0;padding:13px 16px;border-left:6px solid var(--c)}.card p{margin:5px 0}.card small{color:var(--mut);display:block}.lue{opacity:.55}
.tag{float:right;padding:3px 11px;border-radius:99px;font-size:.7rem;font-weight:800;color:#fff;background:var(--c)}
.b{padding:1px 9px;border-radius:99px;font-size:.68rem;font-weight:700;border:1px solid #f59e0b;color:#d97706}.b.real{border-color:#22c55e;color:#16a34a}
.titre{font-weight:800;color:var(--tx);margin:2px 0 6px;font-size:1.1rem}.titre small{color:var(--mut);font-weight:600}.leg{color:var(--mut);font-size:.8rem;margin-top:6px}.leg span{margin-right:12px;font-weight:600}
.modal{position:fixed!important;inset:0;z-index:100;align-items:center;justify-content:center;background:#0f172a66;backdrop-filter:blur(8px)}
.mcard{flex:none!important;height:fit-content;max-width:520px;width:92vw;background:var(--card);border-radius:30px;padding:30px!important;text-align:center;box-shadow:0 30px 90px #0005;gap:12px!important}
.mcard h1{margin:10px 0 4px;color:var(--tx)}.mcard p{color:var(--mut);font-size:1.05rem}.msg{color:#dc2626;font-size:.9rem}
#chat{position:fixed!important;right:22px;bottom:92px;width:380px;max-width:92vw;z-index:50;background:var(--card);border:1px solid var(--bd);border-radius:26px;box-shadow:0 26px 80px #0004;padding:12px!important;gap:8px!important}
#fab{position:fixed!important;right:22px;bottom:22px;z-index:60;width:auto!important;border-radius:99px!important;padding:16px 26px!important;font-weight:800!important;box-shadow:0 14px 40px #0284c788}
.chip{border-radius:99px!important;font-size:.82rem!important;min-width:0!important;background:var(--card)!important;border:1px solid var(--bd)!important;color:var(--ac)!important}.chips{flex-wrap:nowrap!important}
@keyframes in{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}
.toast{position:fixed;right:22px;top:22px;z-index:9999;padding:14px 20px;border-radius:16px;color:#fff;font-weight:700;background:var(--ac,#0284c7);animation:in .4s}
"""

CSS += """
.gradio-container{background:radial-gradient(1000px 520px at 8% -8%,#7dd3fc66,transparent),radial-gradient(900px 560px at 100% 0,#a5b4fc66,transparent),radial-gradient(800px 500px at 50% 115%,#f0abfc33,transparent),var(--bg)!important}
.dark .gradio-container{background:radial-gradient(1000px 520px at 8% -8%,#0e749066,transparent),radial-gradient(900px 560px at 100% 0,#4c1d9566,transparent),radial-gradient(800px 500px at 50% 115%,#1d4ed844,transparent),var(--bg)!important}
::selection{background:#0ea5e955}button{transition:.2s!important}
.head{background:color-mix(in srgb,var(--card) 82%,transparent);backdrop-filter:blur(18px);position:sticky;top:10px;z-index:20}
.brand{flex:none;white-space:nowrap;min-width:250px;display:flex;align-items:center;gap:12px;background:linear-gradient(120deg,#0284c7,#6366f1);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;color:transparent;font-weight:800}
.brand i,.mk{display:grid;place-items:center;width:44px;height:44px;border-radius:15px;font-style:normal;font-size:1.4rem;background:linear-gradient(135deg,#0ea5e9,#6366f1);box-shadow:0 10px 26px #0ea5e988;-webkit-text-fill-color:#fff}
.brand .pill{display:table;margin:3px 0 0;-webkit-text-fill-color:var(--ac);background-clip:padding-box}.head .form,.head label>span{background:transparent!important;border:0!important}.head label>span{padding:0 0 4px!important}
button.primary{background:linear-gradient(120deg,#0ea5e9,#2563eb 60%,#7c3aed)!important;border:0!important;color:#fff!important;font-weight:800!important;box-shadow:0 10px 26px #2563eb55}
button.primary:hover{transform:translateY(-2px);box-shadow:0 16px 36px #2563eb77}
.banner{box-shadow:0 22px 60px color-mix(in srgb,var(--c) 28%,transparent);position:relative;overflow:hidden}
.banner:after{content:"";position:absolute;right:-70px;top:-90px;width:260px;height:260px;border-radius:50%;background:radial-gradient(color-mix(in srgb,var(--c) 30%,transparent),transparent 70%);animation:float 8s ease-in-out infinite}
.banner .ico{animation:beat 2s infinite;box-shadow:0 0 0 0 var(--c)}.banner h2{font-size:2.4rem;font-weight:800;letter-spacing:-.5px}
.banner .lvl b{box-shadow:0 12px 30px color-mix(in srgb,var(--c) 55%,transparent)}
.sc{position:relative;overflow:hidden}.sc:before{content:"";position:absolute;inset:0 0 auto 0;height:4px;background:linear-gradient(90deg,var(--c),color-mix(in srgb,var(--c) 40%,#6366f1))}
.sc .ic:empty{display:none}.sc .ic{position:absolute;right:16px;top:16px;display:grid;place-items:center;width:42px;height:42px;border-radius:14px;font-size:1.3rem;background:color-mix(in srgb,var(--c) 16%,transparent)}
.sc b{background:linear-gradient(120deg,var(--tx),color-mix(in srgb,var(--c) 70%,var(--tx)));-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;color:transparent}
.sc:nth-child(2){animation-delay:.08s}.sc:nth-child(3){animation-delay:.16s}.sc:nth-child(4){animation-delay:.24s}
.panel{box-shadow:0 14px 40px #0284c716}.panel:hover{box-shadow:0 18px 50px #0284c726}
.mcard{border:1px solid var(--bd);box-shadow:0 40px 100px #0006}.mcard .mk{margin:0 auto 4px;width:64px;height:64px;font-size:2rem}
.mcard h1{font-size:2.2rem;font-weight:800;background:linear-gradient(120deg,#0284c7,#7c3aed);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;color:transparent}
#chat{overflow:hidden;padding:0 0 12px!important;border-radius:28px;box-shadow:0 30px 90px #0005}#chat>*{margin-left:12px;margin-right:12px}#chat>*:first-child{margin:0!important;border:0!important;border-radius:0!important}
.chead{display:flex;align-items:center;gap:12px;margin:0!important;padding:16px 18px;color:#fff;background:linear-gradient(120deg,#0ea5e9,#2563eb 60%,#7c3aed)}
.chead .mk{width:40px;height:40px;background:#ffffff2e;box-shadow:none}.chead .pill{background:#ffffff2e;color:#fff;border-color:#ffffff44}.chead small{opacity:.9}
#chat .bot.message{background:color-mix(in srgb,var(--ac) 9%,var(--card))!important;border:1px solid var(--bd)!important;border-radius:20px 20px 20px 6px!important}
#chat .user.message{background:linear-gradient(120deg,#0ea5e9,#2563eb)!important;color:#fff!important;border:0!important;border-radius:20px 20px 6px 20px!important}
#chat [data-testid=bot],#chat [data-testid=user]{background:transparent!important}#chat .user.message *{color:#fff!important}
#fab{background:linear-gradient(120deg,#0ea5e9,#2563eb 60%,#7c3aed)!important;animation:ring 2.6s infinite}
.foot{text-align:center;color:var(--mut);font-size:.85rem;padding:18px 0 90px}.foot b{background:linear-gradient(120deg,#0284c7,#7c3aed);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;color:transparent}
@keyframes beat{0%,100%{transform:scale(1)}50%{transform:scale(1.1)}}@keyframes ring{0%{box-shadow:0 0 0 0 #2563eb88}70%{box-shadow:0 0 0 20px #2563eb00}}
"""
esc = lambda x: "—" if x is None else html.escape(str(x))
dt = lambda ts: esc(str(ts)[:16].replace("T", " "))
badge = lambda x, t: f"<span class='b {'real' if x.get('source') == 'real' else ''}'>{t['reel'] if x.get('source') == 'real' else t['simule']}</span>"
card = lambda c, tag, titre, sous="", corps="", pied="", cl="": (
    f"<div class='card {cl}' style='--c:{c}'><span class=tag>{tag}</span><b>{esc(titre)}</b> <small>{sous}</small>{corps}<small>{pied}</small></div>")

# ---------------------------------- Rendu ------------------------------------
PAGE = """<style>.leaflet-container{background:#dbeafe}.pl{width:22px;height:22px;border-radius:50%;background:var(--c);border:3px solid #fff;animation:pl 1.6s infinite}
@keyframes pl{0%{box-shadow:0 0 0 0 var(--c)}100%{box-shadow:0 0 0 24px transparent}}</style>
<link rel=stylesheet href=https://unpkg.com/leaflet@1.9.4/dist/leaflet.css><script src=https://unpkg.com/leaflet@1.9.4/dist/leaflet.js></script>
<body style=margin:0><div id=m style=height:100vh></div><script>
var m=L.map('m').setView(__CTR__,11),P=__PTS__;L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:18,attribution:'© OpenStreetMap'}).addTo(m);
P.forEach(p=>{var o=p[4]=='a'||p[4]=='u'?L.marker([p[0],p[1]],{icon:L.divIcon({className:'',html:'<div class="pl" style="--c:'+p[2]+'"></div>',iconSize:[22,22]})})
:L.circleMarker([p[0],p[1]],{radius:8,color:'#fff',weight:1.5,fillColor:p[2],fillOpacity:.9});o.addTo(m).bindPopup(p[3])});</script>"""


def pt(zid, lat, lon, couleur, genre, titre, *lignes):
    """Point de carte (a/u : marqueur qui pulse). Les quartiers d'une commune partagent ses coordonnées : léger décalage."""
    h = zlib.crc32(str(zid).encode())
    return [lat + ((h % 100) - 50) * 6e-4, lon + (((h // 100) % 100) - 50) * 6e-4, couleur, f"<b>{esc(titre)}</b><br>" + "<br>".join(map(str, lignes)), genre]


def carte(pts, ctr, t):
    leg = "".join(f"<span style='color:{c}'>● {n}</span>" for c, n in ((COUL["Elevé"], t["n_Elevé"]), (COUL["Moyen"], t["n_Moyen"]), (COUL["Faible"], t["n_Faible"]), ("#8b5cf6", t["cit"])))
    page = PAGE.replace("__PTS__", json.dumps(pts)).replace("__CTR__", json.dumps(ctr))
    return (f"<div class=titre>{t['carte_t']} <small>· {t['approx']}</small></div><iframe srcdoc=\"{html.escape(page, quote=True)}\" "
            f"style='width:100%;height:340px;border:0;border-radius:20px'></iframe><div class=leg>{leg}</div>")


def courbe(serie, seuil, t):
    if len(serie) < 2:
        return ""
    W, H, p = 560, 230, 38
    mx = max([v for _, v in serie] + [seuil or 0]) * 1.15 or 1
    X, Y = (lambda i: p + i * (W - 2 * p) / (len(serie) - 1)), (lambda v: H - p - v / mx * (H - 2 * p))
    pts = " ".join(f"{X(i):.0f},{Y(v):.0f}" for i, (_, v) in enumerate(serie))
    pts_svg = "".join(f"<circle cx={X(i):.0f} cy={Y(v):.0f} r=5 fill='#fff' stroke='#ef4444' stroke-width=3 /><text x={X(i):.0f} y={H - 10} font-size=10 text-anchor=middle fill='#94a3b8'>{esc(nom_sc(l)[:13])}</text>"
                      for i, (l, v) in enumerate(serie))
    return (f"<div class=titre>{t['courbe_t']}</div><svg viewBox='0 0 {W} {H}' style='width:100%'><line x1={p} x2={W - p} y1={Y(seuil or 0):.0f} y2={Y(seuil or 0):.0f} "
            f"stroke='#ef4444' stroke-dasharray='6 5' /><polyline points='{pts}' fill=none stroke='#ef4444' stroke-width=3 />{pts_svg}</svg>")


def vue(s, t, geo, nsig):
    """Bannière OUI/NON + 4 cartes de statistiques pour la zone s."""
    c, pct = COUL[s["niv"]], round(100 * s["eau"] / s["seuil"]) if s["seuil"] else 0
    mot = {"Elevé": t["oui"], "Moyen": t["vig"], "Faible": t["non"]}.get(s["niv"], "?")
    src = f"{t['live']}" if s["src"] == "api" else f"{t['sim']} : {nom_sc(s['scen'])}"
    banniere = (f"<div class=banner style='--c:{c}'><div class=ico>⚠️</div><div class=grow><small>{t['q'].upper()} <span class=pill>{t['geo'] if geo else esc(s['commune'])}</span>"
                f"<span class=pill>{src}</span></small><h2><b>{mot}</b> • {esc(s['nom'])}</h2><div>{t['adv_' + s['niv']] if s['niv'] in COUL else ''}</div></div>"
                f"<div class=lvl>{t['niv'].upper()}<br><b>{pct}%</b></div></div>")
    ring = (f"<svg viewBox='0 0 90 90' width=84><circle cx=45 cy=45 r=36 fill=none stroke='var(--bd)' stroke-width=9 /><circle cx=45 cy=45 r=36 fill=none stroke='{c}' stroke-width=9 "
            f"stroke-linecap=round stroke-dasharray='{min(pct, 100) * 2.26:.0f} 226' transform='rotate(-90 45 45)' /><text x=45 y=50 text-anchor=middle font-weight=800 fill='var(--tx)'>{pct}%</text></svg>")
    sc = lambda ico, col, titre, big, sous, extra="": (f"<div class=sc style='--c:{col}'><span class=ic>{ico}</span><div class=r><div><small>{titre}</small><b>{big}</b>"
                                                      f"<span>{sous}</span></div>{extra}</div></div>")
    stats = ("<div class=stats>" + sc("🛡️", c, t["c1"], t["n_" + s["niv"]], esc(s["just"])) + sc("🌧️", "#0ea5e9", t["c2"], f"{s['pluie']} <small>mm</small>", t["fort"] if (s["pluie"] or 0) >= 50 else "")
             + sc("", c, t["c3"], f"{s['eau']} <small>cm</small>", f"{t['seuil']} : {s['seuil']} cm", ring) + sc("📝", "#8b5cf6", t["c4"], nsig, esc(s["commune"])) + "</div>")
    return banniere, stats


def liste(items, t, notif=False):
    """Cartes HTML d'alertes, ou de notifications si notif=True."""
    out = []
    for x in items:
        e, s = x.get("water_level_cm"), x.get("alerte_level_cm")
        corps = f"<p>{esc(x['message'])}</p>" if notif else f"<p>💧 {esc(e)} cm / {t['seuil']} {esc(s)} cm</p>"
        tag, c = (t["lue" if x["read"] else "nonlue"], "#94a3b8" if x["read"] else "#ef4444") if notif else (t["danger"], "#ef4444")
        out.append(card(c, tag, x["quartier"] or x["zone_id"], f"{esc(x.get('commune'))}", corps, f"{dt(x['timestamp'])} · {badge(x, t)}", "lue" if notif and x["read"] else ""))
    return "".join(out) or card("#38bdf8", "—", t["rien"])


def liste_sig(rs, t):
    ok = lambda r: r["verification_status"] == "verified"
    return "".join(card("#22c55e" if ok(r) else "#8b5cf6", t["verif" if ok(r) else "nonverif"], r["zone_id"], "", f"<p>{esc(r['description'])}</p>",
                        f"{dt(r['timestamp'])} · {badge(r, t)}") for r in rs[:6]) or card("#38bdf8", "—", t["rien"])


def points(s, t, scen, zones, da, lat, lon):
    pts, ds = [], dataset()
    for zid, mesures in ds.items():  # toutes les zones : mesure réelle de l'API si elle existe, sinon scénario simulé
        m, z = mesures.get(scen) or next(iter(mesures.values())), zones.get(zid)
        e, sl, p = (z["latest_water_level_cm"], z["alerte_level_cm"], z["precipitation_mm"]) if z else (m["water_level_cm"], m["alerte_level_cm"], m["precipitation_mm"])
        n = niveau(e, sl, p)[0]
        pts.append(pt(zid, m["latitude"], m["longitude"], COUL[n], "z", m["quartier"], f"{esc(m['commune'])}, {esc(m['region'])}", t["n_" + n],
                      f"💧 {e} cm / {t['seuil']} {sl} cm · 🌧 {p} mm", t["live"] if z else t["sim"]))
    for r in _lire():  # signalements citoyens (violet)
        m = next(iter(ds.get(r["zone_id"], {}).values()), None)
        if m:
            pts.append(pt(r["zone_id"] + r["report_id"], m["latitude"], m["longitude"], "#8b5cf6", "z", f"📝 {t['cit']}", esc(r["description"]), dt(r["timestamp"])))
    for a in da:  # alertes (rouge qui pulse)
        if a.get("latitude") is not None:
            pts.append(pt(a["zone_id"], a["latitude"], a["longitude"], "#ef4444", "a", "🚨 " + str(a["quartier"]), f"💧 {a['water_level_cm']} cm / {t['seuil']} {a['alerte_level_cm']} cm", badge(a, t)))
    if s and s["lat"] is not None:
        pts.append(pt(s["zid"], s["lat"], s["lon"], COUL[s["niv"]], "a", s["nom"], t["n_" + s["niv"]]))
    if lat is not None and lon is not None:
        pts.append([lat, lon, "#0284c7", "📍", "u"])
    return pts


def maj(zone, l, scen, lat, lon, geo):
    t = T[l]
    (z, e1), (a, e2), (n, e3) = (appel_api("GET", p) for p in ("/zones", "/alerts", "/notifications"))
    zones, da = {q["zone_id"]: q for q in (z or {}).get("zones", [])}, dernieres((a or {}).get("alerts", []))
    notifs, s = ((n or {}).get("notifications", []))[::-1], situation(zone, scen) if zone else None
    rs, _ = signalements(zone) if zone else ([], None)
    err = e1 or e2 or e3
    ban, stats = vue(s, t, geo, len(rs)) if s else (card("#38bdf8", "—", t["rien"]), "")
    ctr = [s["lat"], s["lon"]] if s and s["lat"] is not None else [14.75, -17.3]
    ban = (card("#ef4444", "⚠️", t["api_ko"], "", f"<p>{esc(err)}</p>") if err else "") + ban
    titre = lambda k, n: f"<div class=titre>{t[k]} <small>({n})</small></div>"
    choix = [(f"{x['quartier'] or x['zone_id']} · {str(x['timestamp'])[:16]}", x["notification_id"]) for x in notifs if not x["read"]]
    head = f"<div class=chead><div class=mk>💬</div><div><b>Sunu</b> <span class=pill>{esc(s['nom'] if s else '—')}</span><br><small>🟢 {t['en_ligne']}</small></div></div>"
    return (ban, stats, carte(points(s, t, scen, zones, da, lat, lon), ctr, t), courbe(s["serie"], s["seuil"], t) if s else "",
            titre("al_t", len(da)) + liste(da[:5], t), titre("no_t", len(notifs)) + liste(notifs[:5], t, True), titre("sg_t", len(rs)) + liste_sig(rs, t),
            gr.update(choices=choix, value=None), (n or {}).get("unread"), head)


# ------------------------------ Actions utilisateur ---------------------------
def apres_gps(lat, lon, statut, l):
    t = T[l]
    if statut == "ok":
        zones, err = chercher_zones(lat, lon, 20)
        if zones:
            return gr.update(value=zones[0]["zone_id"]), True, gr.update(visible=False), ""
        msg = err or t["no_zone"]
    else:
        msg = t.get(f"gps_{statut}", t["gps_unavailable"])
    gr.Warning(msg)
    return gr.update(), False, gr.update(), f"<div class=msg>⚠️ {esc(msg)}</div>"


def signaler(zone, desc, l):
    msg = enregistrer_signalement(zone, desc) if zone else "Erreur : choisissez un quartier."
    ko = msg.startswith("Erreur")
    (gr.Warning if ko else gr.Info)(msg)
    return desc if ko else "", gr.update(visible=ko)


def charger_quartiers():
    try:
        ch = quartiers()
    except Exception:  # fichier illisible : saisie libre
        return gr.update()
    return gr.update(choices=ch, value=next((v for _, v in ch if v == "DAKAR_JAXAAY_1"), ch[0][1] if ch else None))


def texte(c):
    return c if isinstance(c, str) else " ".join(map(texte, c)) if isinstance(c, list) else c.get("text", "") if isinstance(c, dict) else str(c)


def envoyer(message, hist, zone, lat, lon, l):
    message, hist = texte(message).strip(), hist or []
    if not message:
        return hist, ""
    passe = [{"role": m["role"], "content": texte(m["content"]).split("\n\n_🔧")[0]} for m in hist[1:] if m.get("role") in ("user", "assistant")]
    ctx = f"\n[Contexte : quartier sélectionné = {zone}" + (f" ; position GPS du navigateur (autorisée) = {lat}, {lon}" if lat is not None and lon is not None else "") + "]"
    rep, utilises = repondre(message + ctx, passe, langue=l)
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
LOAD_JS = ("() => { document.body.classList.remove('dark'); try { const p = JSON.parse(localStorage.getItem('sunu_prefs'));"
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
html_t = lambda f: reg(gr.HTML(f("fr")), lambda l: gr.update(value=f(l)))
CHIPS = ("q1", "q2", "q3")
DEMARRAGE = None

with gr.Blocks(title="SunuAlert") as demo:
    gr.HTML(f"<style>{CSS}</style>")
    with gr.Column(elem_classes="modal") as m_start:  # écran de démarrage
        with gr.Column(elem_classes="mcard"):
            html_t(lambda l: f"<div class=mk>🌊</div><span class=pill>{T[l]['badge']}</span><h1>SunuAlert</h1><p>{T[l]['start']}</p>")
            go, manuel = val(gr.Button(T["fr"]["geoloc"], variant="primary", size="lg"), "geoloc"), val(gr.Button(T["fr"]["manuel"]), "manuel")
            start_msg = gr.HTML()
    with gr.Column(elem_classes="modal", visible=False) as m_sig:  # signalement
        with gr.Column(elem_classes="mcard"):
            html_t(lambda l: f"<h2>⚠️ {T[l]['sig_t']}</h2>")
            desc = reg(gr.Textbox(lines=4, show_label=False, placeholder=T["fr"]["sig_ph"]), lambda l: gr.update(placeholder=T[l]["sig_ph"]))
            with gr.Row():
                sig_ok, sig_no = val(gr.Button(T["fr"]["sig_ok"], variant="primary"), "sig_ok"), val(gr.Button(T["fr"]["annuler"]), "annuler")
    with gr.Row(elem_classes="head"):
        with gr.Column(scale=0, min_width=290):
            html_t(lambda l: f"<div class=brand><i>🌊</i><div>SunuAlert<span class=pill>{T[l]['badge']}</span></div></div>")
        with gr.Column(scale=3, min_width=220):
            zone = lab(gr.Dropdown([], label=T["fr"]["zone"], allow_custom_value=True, filterable=True), "zone")
        with gr.Column(scale=0, min_width=190):
            lang = gr.Radio([("FR", "fr"), ("WO", "wo"), ("EN", "en")], value="fr", show_label=False, elem_classes="seg")
        b_sig = val(gr.Button(T["fr"]["signaler"], scale=1, elem_classes="sigbtn"), "signaler")
    banner, stats = gr.HTML(), gr.HTML()
    with gr.Row(equal_height=False):
        with gr.Column(scale=3, elem_classes="panel"):
            carte_h = gr.HTML()
        with gr.Column(scale=2, elem_classes="panel"):
            courbe_h = gr.HTML()
    with gr.Row(equal_height=False):
        al_h, no_h, sg_h = gr.HTML(), gr.HTML(), gr.HTML()
    with gr.Row():
        dd = lab(gr.Dropdown([], label=T["fr"]["choisir"], scale=3), "choisir")
        btn_m, btn_t = val(gr.Button(T["fr"]["marquer"], variant="primary"), "marquer"), val(gr.Button(T["fr"]["lire"]), "lire")
    with gr.Accordion(T["fr"]["prefs"], open=False) as acc:
        reg(acc, lambda l: gr.update(label=T[l]["prefs"]))
        p_visuel, p_son = lab(gr.Checkbox(True, label=T["fr"]["p_visuel"]), "p_visuel"), lab(gr.Checkbox(False, label=T["fr"]["p_son"]), "p_son")
        p_scen = reg(gr.Dropdown([(nom_sc(k), k) for k in SCEN], value="eau_proche_seuil", label=T["fr"]["scenario"]), lambda l: gr.update(label=T[l]["scenario"]))
        with gr.Row():
            b_loc, b_dark = val(gr.Button(T["fr"]["geoloc"]), "geoloc"), val(gr.Button(T["fr"]["theme"]), "theme")
    with gr.Column(elem_id="chat", visible=False) as chat_col:  # chat flottant « Sunu »
        chat_head = gr.HTML()
        try:
            bot = gr.Chatbot(type="messages", height=300, value=[{"role": "assistant", "content": T["fr"]["hello"]}], show_label=False)
        except TypeError:  # Gradio 6 : « messages » est le seul format
            bot = gr.Chatbot(height=300, value=[{"role": "assistant", "content": T["fr"]["hello"]}], show_label=False)
        with gr.Row(elem_classes="chips"):
            chips = [val(gr.Button(T["fr"][k], size="sm", elem_classes="chip"), k) for k in CHIPS]
        with gr.Row():
            msg = reg(gr.Textbox(placeholder=T["fr"]["ph"], show_label=False, scale=5), lambda l: gr.update(placeholder=T[l]["ph"]))
            envoi = gr.Button("➤", variant="primary", scale=0, min_width=50)
    html_t(lambda l: f"<div class=foot><b>SunuAlert</b> · {T[l]['slogan']} · Hackathon Agents IA ISI 2026</div>")
    fab = gr.Button("Sunu 💬", elem_id="fab", variant="primary")
    lat, lon, statut, n_nl = gr.Number(elem_classes="cache"), gr.Number(elem_classes="cache"), gr.Textbox(elem_classes="cache"), gr.Number(elem_classes="cache")
    geo, ouvert = gr.State(False), gr.State(False)

    # Branchements
    ins, outs = [zone, lang, p_scen, lat, lon, geo], [banner, stats, carte_h, courbe_h, al_h, no_h, sg_h, dd, n_nl, chat_head]

    def rafraichir(evt):  # met à jour tout le tableau de bord, puis déclenche l'alerte visuelle ou sonore
        evt.then(maj, ins, outs).then(None, [n_nl, p_son, p_visuel], None, js=ALERT_JS)

    PREFS = [p_visuel, p_son, p_scen, lang]
    rafraichir(demo.load(None, None, PREFS, js=LOAD_JS).then(charger_quartiers, None, zone))
    rafraichir(gr.Timer(30).tick(lambda: None))
    rafraichir(zone.change(lambda: None))
    rafraichir(p_scen.change(lambda: None))
    rafraichir(lang.change(lambda l: [f(l) for _, f in REG], lang, [c for c, _ in REG]))
    for b, vis in ((go, True), (b_loc, False)):
        rafraichir(b.click(None, None, [lat, lon, statut], js=GPS_JS).then(apres_gps, [lat, lon, statut, lang], [zone, geo, m_start, start_msg]))
    manuel.click(lambda: gr.update(visible=False), None, m_start)
    b_dark.click(None, None, None, js="() => document.body.classList.toggle('dark')")
    b_sig.click(lambda: gr.update(visible=True), None, m_sig)
    sig_no.click(lambda: gr.update(visible=False), None, m_sig)
    rafraichir(sig_ok.click(signaler, [zone, desc, lang], [desc, m_sig]))
    rafraichir(btn_m.click(marquer, dd, None))
    rafraichir(btn_t.click(marquer_tout, None, None))
    fab.click(lambda o: (gr.update(visible=not o), not o), ouvert, [chat_col, ouvert])
    chat = [bot, zone, lat, lon, lang]
    msg.submit(envoyer, [msg] + chat, [bot, msg])
    envoi.click(envoyer, [msg] + chat, [bot, msg])
    for k, b in zip(CHIPS, chips):
        b.click(lambda hist, z, la, lo, l, k=k: envoyer(T[l][k + "m"], hist, z, la, lo, l), chat, [bot, msg])
    for c in PREFS:
        c.change(None, PREFS, None, js=SAVE_JS)

if __name__ == "__main__":
    DEMARRAGE = demarrer_api()  # démarre l'API toute seule si elle n'est pas déjà lancée
    print("API :", "en ligne" if DEMARRAGE is None else DEMARRAGE)
    demo.launch(share="google.colab" in sys.modules)