"""SUNU ALERT · interface Gradio (tableau de bord sur une page).
Lancer l'API : uvicorn communication.main:app --port 8000   puis, dans un autre terminal : python app.py"""
import html
import json
import math
import os
import zlib
import sys
from functools import lru_cache

import gradio as gr
import requests

import evaluer_zone as ez
from agent import (API, CLE_OK, DATASET, MODELE, appel_api, dernieres, enregistrer_signalement, marquer_notification_lue, niveau, repondre, scenario_zone,
                   signalements, synchroniser)

# ------------------------------------------------------------------ Textes FR | EN | Wolof
# Wolof : traduction de travail, à faire relire par un locuteur natif (si la case est vide, le français est utilisé).
_TXT = """
badge_demo|Mode démo • Données simulées|Demo mode • Simulated data|Mode démo • Done yu ñu defar
avert|Données simulées : ne remplace pas une alerte officielle.|Simulated data: not an official alert.|Xibaar yu ñuy defar la : du artu bu nga xam.
acc_p|Découvrez instantanément s'il existe un risque d'inondation dans votre quartier au Sénégal, à partir du niveau d'eau et de la pluie.|Instantly find out whether your neighborhood in Senegal is at risk of flooding, based on water level and rainfall.|Xoolal ci saa si ndax am na risku mbënn ci sa gox ci Senegaal, ci tolluwaayu ndox mi ak taw bi.
acc_geo|Me géolocaliser|Locate me|Wutal sama bérab
acc_man|Choisir un quartier manuellement|Choose a neighborhood manually|Tànn gox bi say boppam
acc_note|Si la position est refusée, choisissez votre quartier dans la liste.|If location is denied, pick your neighborhood from the list.|Soo bañee joxe sa bérab, tànnal sa gox ci liste bi.
question|RISQUE D'INONDATION DANS VOTRE QUARTIER ?|FLOOD RISK IN YOUR NEIGHBORHOOD?|NDAX AM NA RISKU MBËNN CI SA GOX ?
geolocalise|Géolocalisé|Geolocated|Gis nañu fi nga nekk
rep_Faible|NON|NO|DÉEDÉET
rep_Moyen|VIGILANCE|WATCH|MOYTUL
rep_Elevé|OUI|YES|WAAW
rep_?|?|?|?
niv_alerte|NIVEAU D'ALERTE|ALERT LEVEL|TOLLUWAAYU ARTU
n_Faible|Faible|Low|Tuuti
n_Moyen|Modéré|Moderate|Diggu
n_Elevé|Élevé|High|Rëy
n_?|Inconnu|Unknown|Xamuñu
c_Faible|Situation normale : restez informé et surveillez les prochaines mesures.|Normal situation: stay informed and watch the next measurements.|Lépp a ngi jaar yoon : toppal xibaar yi te xool natt yi di ñëw.
c_Moyen|Vigilance : surveillez la montée de l'eau et évitez les zones basses.|Stay alert: watch the water level and avoid low-lying areas.|Teeylul : xoolal ndax ndox mi dafay yéeg, te moytul bérab yu suufe.
c_Elevé|Alerte élevée : surélevez vos biens, évitez les zones inondées, mettez-vous en hauteur et appelez le 18 ou le 1818.|High alert: raise your belongings, avoid flooded areas, move to higher ground and call 18 or 1818.|Artu bu rëy : yékkatil sa yëf, moytul bérab yi ndox fees, yéegal ci kaw te woo 18 walla 1818.
c_?|Données insuffisantes pour évaluer le risque.|Not enough data to assess the risk.|Done yi doyuñu ngir natt risk bi.
k_eau|NIVEAU D'EAU|WATER LEVEL|TOLLUWAAYU NDOX
k_eau_s|Seuil d'alerte : {s} cm|Alert threshold: {s} cm|Dayob artu bi : {s} cm
k_pluie|PLUIE (24 H)|RAINFALL (24 H)|TAW (24 WAXTU)
p_crit|Seuil critique dépassé|Critical threshold exceeded|Jàll na dayo bu garaaw bi
p_soutenue|Pluie soutenue|Sustained rain|Taw bu bari
p_faible|Pluie faible|Light rain|Taw bu néew
k_seuil|REMPLISSAGE DU SEUIL|THRESHOLD FILLED|FEESAAYU DAYO BI
k_seuil_s|{p} % du seuil d'alerte|{p}% of the alert threshold|{p} % ci dayob artu bi
k_lieu|LOCALISATION|LOCATION|BÉRAB BI
k_lieu_s|Position approximative|Approximate position|Bérab bi jege na, du bu wóor
carte_t|Carte des quartiers surveillés|Map of monitored neighborhoods|Kàrtu gox yi ñuy topp
carte_s|Cliquez sur un point pour changer de quartier|Click a dot to change neighborhood|Bësal ci benn point ngir soppi gox
nopt|Pas de mesure|No data|Amul natt
vue|Données affichées|Data shown|Done yi ñuy wane
direct|Direct (API)|Live (API)|Direct (API)
stats_t|Statistiques & analyse|Statistics & analysis|Lim yi ak càmbar gi
stats_s|Niveau d'eau par scénario et critères du verdict|Water level by scenario and verdict criteria|Tolluwaayu ndox ci senaryo bu nekk ak li tax ñu àtte
facteurs|CRITÈRES DU VERDICT|VERDICT CRITERIA|LI ÑU SUKKANDIKU
f_eau|Niveau d'eau|Water level|Tolluwaayu ndox
f_pluie|Pluviométrie (24 h)|Rainfall (24 h)|Taw (24 waxtu)
seuil|seuil|threshold|dayo
src_api|Mesure reçue par l'API|Measurement received by the API|Natt bu API bi jot
src_ds|Dataset, scénario|Dataset, scenario|Dataset, senaryo
src_fb|Pas de mesure en direct : scénario simulé choisi d'après les signalements du quartier.|No live data: simulated scenario chosen from the neighborhood's reports.|Amul natt ci saa si : senaryo bu ñu defar lañu tànn ci yëgle yi ci gox bi.
api_ko|API injoignable : affichage des données du dataset.|API unreachable: showing dataset data.|API bi tontuwul : ñu ngi wane done dataset bi.
simule|SIMULÉ|SIMULATED|ÑU DEFAR
reel|RÉEL|REAL|DËGG
sc_direct|Direct|Live|Direct
sc_zone_calme|Zone calme|Calm zone|Gox bu dal
sc_eau_proche_seuil|Eau proche du seuil|Water near threshold|Ndox mi jege na dayo bi
sc_pluie_moyenne|Pluie moyenne|Moderate rain|Taw bu yem
sc_pluie_extreme|Pluie extrême|Extreme rain|Taw bu metti lool
sc_seuil_depasse|Seuil dépassé|Threshold exceeded|Jàll na dayo bi
ss_zone_calme|Calme|Calm|Dal
ss_eau_proche_seuil|Proche seuil|Near|Jege na
ss_pluie_moyenne|Pluie moy.|Rain mid|Taw bu yem
ss_pluie_extreme|Pluie ext.|Rain ext.|Taw bu rëy
ss_seuil_depasse|Dépassé|Over|Jàll na
signaler|Signaler|Report|Yëgle
sig_t|Signaler une inondation|Report a flood|Yëgle mbënn
sig_zone|Quartier concerné|Neighborhood|Gox bi
sig_niv|Niveau d'eau observé|Observed water level|Tolluwaayu ndox mi nga gis
sig_com|Commentaire (optionnel)|Comment (optional)|Leeral (soo bëggee)
sig_ph|Ex : carrefour principal impraticable…|E.g. main crossroads impassable…|Misaal : ñaari yoon yu dajeewul, kenn mënu fa jaar…
sig_pub|Publier le signalement|Submit report|Bind yëgle bi
sig_rec|Derniers signalements|Latest reports|Yëgle yu mujj
o1|Flaque / chevilles (~10 cm)|Puddle / ankles (~10 cm)|Ndox ci tànk (~10 cm)
o2|Mollets (~30 cm)|Calves (~30 cm)|Ndox ci yeel (~30 cm)
o3|Genoux (~50 cm)|Knees (~50 cm)|Ndox ci óom (~50 cm)
o4|Taille ou plus (~100 cm)|Waist or more (~100 cm)|Ndox ci ndigg walla lu ko ëpp (~100 cm)
verif|VÉRIFIÉ|VERIFIED|WÓORLOO NAÑU KO
nonverif|NON VÉRIFIÉ|UNVERIFIED|WÓORLOOWUÑU KO
chat_t|Sunu · assistant SUNU ALERT|Sunu · SUNU ALERT assistant|Sunu · ndimbalu SUNU ALERT
chat_hello|Bonjour, je suis **Sunu**. Posez-moi vos questions sur le risque d'inondation, la pluie ou les consignes de sécurité.|Hello, I'm **Sunu**. Ask me about flood risk, rain or safety tips.|Nanga def, man la **Sunu**. Laaj ma lu jëm ci risku mbënn, taw bi walla ni nga mënee moytu musiba.
chat_ph|Posez une question à Sunu…|Ask Sunu a question…|Laajal Sunu…
ch1|Risque ici ?|Risk here?|Ndax am na risk fii ?
ch2|Pluie ?|Rain?|Taw bi ?
ch3|Conseils|Advice|Ndigal yi
q1|Quel est le niveau de risque d'inondation à {z} ?|What is the flood risk level in {z}?|Ban tolluwaayu risku mbënn moo am ci {z} ?
q2|Quelle est la pluie en 24 heures à {z} et que signifie-t-elle ?|How much rain in 24 hours in {z} and what does it mean?|Ñaata la taw ci 24 waxtu ci {z} te lu muy tekki ?
q3|Quels conseils de sécurité donner aux habitants de {z} ?|What safety advice for residents of {z}?|Yan ndigal ngay jox waa {z} ?
alertes_t|Alertes & notifications|Alerts & notifications|Artu yi
recent_a|Alertes récentes|Recent alerts|Artu yu mujj yi
recent_n|Notifications|Notifications|Artu yi ñu jot
rien|Rien à afficher pour le moment.|Nothing to show for now.|Amul dara leegi.
danger|DANGER|DANGER|MUSIBA
nonlue|NON LUE|UNREAD|JÀNGAGUL
lue|LUE|READ|JÀNG NA
tout_lu|✅ Tout marquer comme lu|✅ Mark all as read|✅ Def ko yépp ñu jàng ko
gps_ok|Position trouvée : quartier le plus proche « {q} » ({d} km).|Position found: nearest neighborhood “{q}” ({d} km).|Gis nañu fi nga nekk : gox bi gëna jege mooy « {q} » ({d} km).
gps_loin|Aucun quartier surveillé près de vous : le plus proche est « {q} » ({d} km).|No monitored neighborhood near you: the closest is “{q}” ({d} km).|Amul gox bu ñuy topp ci sa wet : bi gëna jege mooy « {q} » ({d} km).
gps_denied|Autorisation GPS refusée : autorisez la localisation puis réessayez.|GPS permission denied: allow location and retry.|Ndigal GPS bi dafa tere : nangul ko te jéemaat.
gps_unavailable|Position indisponible (GPS éteint ou pas de signal).|Position unavailable (GPS off or no signal).|Bérab bi amul (GPS dafa tëj walla amul signal).
gps_timeout|Délai dépassé : position non obtenue à temps.|Timed out: position not obtained in time.|Waxtu bi jàll na : bérab bi amul.
gps_insecure|Géolocalisation impossible : HTTPS ou localhost requis.|Geolocation unavailable: HTTPS or localhost required.|Géolocalisation mënul : soxla HTTPS walla localhost.
theme|Changer de thème|Switch theme|Soppi melokaan wi
aide|Demander de l'aide|Ask for help|Laaj ndimbal
aide_urg|En danger ? Appelez d'abord le 18 (sapeurs-pompiers).|In danger? Call 18 (fire brigade) first.|Ndax yaa ngi ci musiba ? Jëkkal woo 18 (sapeurs-pompiers).
aide_desc|Que se passe-t-il ?|What is happening?|Lu xew ?
aide_ph|Ex : l'eau entre chez moi, une personne âgée ne peut pas marcher|E.g. water is coming in, an elderly person cannot walk|Misaal : ndox mi ngi dugg sama kër, am na mag mu mënul dox
aide_env|Envoyer la demande|Send request|Yónnee ndimbal bi ñuy laaj
cpt_t|Mon compte|My account|Sama kont
cpt_nom|Nom (pour créer un compte)|Name (to create an account)|Tur (ngir ubbi kont)
cpt_tel|Téléphone|Phone number|Telefon
cpt_mdp|Mot de passe (8 caractères minimum)|Password (at least 8 characters)|Mot de passe (8 caractères walla lu ko ëpp)
cpt_in|Se connecter|Sign in|Dugg
cpt_new|Créer un compte|Create account|Ubbi kont
cpt_out|Se déconnecter|Sign out|Génn
cpt_ok|Connecté : {n} ({t}). Vos demandes d'aide portent votre nom.|Signed in: {n} ({t}). Your help requests carry your name.|Dugg nga : {n} ({t}). Sa ndimbal yi dañuy am sa tur.
cpt_non|Vous n'êtes pas connecté.|You are not signed in.|Duggagoo.
cpt_401|Téléphone ou mot de passe incorrect.|Wrong phone number or password.|Nimero bi walla mot de passe bi baaxul.
cpt_409|Ce numéro a déjà un compte : connectez-vous.|This number already has an account: sign in.|Nimero bii am na kont ba noppi : duggal.
cpt_champs|Vérifiez les champs : nom, téléphone (9 à 15 chiffres) et mot de passe (8 caractères minimum).|Check the fields: name, phone (9 to 15 digits) and password (at least 8 characters).|Xoolaat : tur, telefon (9 ba 15 chiffres) ak mot de passe (8 caractères walla lu ko ëpp).
cpt_panne|Service indisponible. Réessayez plus tard.|Service unavailable. Try again later.|Service bi doxul. Jéemaatal ci kanam.
aide_tel|Votre numéro (pour vous rappeler)|Your phone number (so we can call back)|Sa nimero (ngir ñu woo la)
aide_sans_tel|Aucun numéro indiqué : personne ne pourra vous rappeler.|No phone number given: nobody can call you back.|Joxewoo nimero : kenn du la mëna woowaat.
aide_ok|Demande n° {n} enregistrée. Les secours ne sont PAS prévenus automatiquement : appelez le 18.|Request no. {n} saved. Rescuers are NOT alerted automatically: call 18.|Bind nañu sa laaj n° {n}. Secours yi YËGUÑU ci seen bopp : wool 18.
aide_echec|La demande n'a PAS été enregistrée. Appelez le 18.|Your request was NOT saved. Call 18.|Sa laaj BINDUÑU ko. Wool 18.
aide_gps|Position GPS jointe.|GPS position attached.|Sa bérab (GPS) bokk na ci.
aide_sans_gps|Position GPS non jointe : précisez votre adresse au téléphone.|No GPS position attached: give your address on the phone.|Sa bérab (GPS) bokku ci : waxal fi nga nekk ci telefon.
"""
T = {l: {} for l in ("fr", "en", "wo")}
for _ligne in _TXT.strip().splitlines():
    _k, *_v = _ligne.split("|")
    _v = [x.strip() for x in _v] + [""] * 3
    for _i, _l in enumerate(T):
        T[_l][_k] = _v[_i] or _v[0]

SCEN = ["zone_calme", "eau_proche_seuil", "pluie_moyenne", "pluie_extreme", "seuil_depasse"]
COUL = {"Faible": "#10b981", "Moyen": "#f59e0b", "Elevé": "#e11d48", "?": "#94a3b8"}
OBS = ["o1", "o2", "o3", "o4"]
esc = lambda x: "—" if x is None else html.escape(str(x))
dt = lambda ts: esc(str(ts)[:16].replace("T", " "))
nombre = lambda x: ("—" if x is None else str(int(x)) if float(x).is_integer() else f"{float(x):.1f}")

# ------------------------------------------------------------------ Données (dataset + API)


@lru_cache(maxsize=1)
def _dataset():
    """(zones, mesures par zone et scénario) lus dans dataset.json."""
    zones, par_zone = {}, {}
    for i, m in enumerate(ez.charger_mesures(DATASET) if DATASET else []):
        zones[m["zone_id"]] = {k: m.get(k) for k in ("zone_id", "quartier", "commune", "region", "latitude", "longitude")}
        ancien = par_zone.setdefault(m["zone_id"], {}).get(m["scenario"])
        if ancien is None or (str(m["timestamp"]), i) >= (str(ancien["timestamp"]), ancien["_i"]):
            par_zone[m["zone_id"]][m["scenario"]] = dict(m, _i=i)
    return zones, par_zone


def zones_connues():
    zones = dict(_dataset()[0])
    if not zones:  # pas de dataset : on prend les zones déjà vues par l'API
        for q in (appel_api("GET", "/zones")[0] or {}).get("zones", []):
            zones[q["zone_id"]] = {k: q.get(k) for k in ("zone_id", "quartier", "commune", "region", "latitude", "longitude")}
    return zones


nom_zone = lambda z: f"{z['quartier'] or z['zone_id']} · {z['commune']}"
CHOIX_ZONES = sorted(((nom_zone(z), zid) for zid, z in zones_connues().items()), key=lambda c: c[0].lower())


def zone_par_defaut():
    for nom in ("DAKAR_PIKINE", "GUINAW"):  # quartier de démonstration s'il existe
        for _, zid in CHOIX_ZONES:
            if nom in zid:
                return zid
    return CHOIX_ZONES[0][1] if CHOIX_ZONES else None


def mesure_zone(zid, sc):
    """(mesure, source, note) : « direct » = dernière mesure reçue par l'API ; sinon un scénario du dataset."""
    if sc == "direct":
        d, err = appel_api("GET", f"/agent-input/{zid}")
        ms = (d or {}).get("measurements") or []
        if ms:
            return max(ms, key=lambda m: str(m["timestamp"])), "api", None
        sc, note = scenario_zone(zid), ("api_ko" if err else "src_fb")
    else:
        note = None
    return _dataset()[1].get(zid, {}).get(sc), "dataset:" + sc, note


def niveaux_carte(sc):
    """{zone_id: niveau} pour tous les quartiers, pour la carte."""
    zones, par_zone = _dataset()
    if sc == "direct":
        out = {}
        for q in (appel_api("GET", "/zones")[0] or {}).get("zones", []):
            if q.get("alerte_level_cm") and q.get("latest_water_level_cm") is not None:
                out[q["zone_id"]] = niveau(q["latest_water_level_cm"], q["alerte_level_cm"], q.get("precipitation_mm"))[0]
        for zid in zones:  # quartiers sans mesure en direct : scénario simulé déduit de leur signalement
            if zid not in out and (m := par_zone.get(zid, {}).get(scenario_zone(zid))):
                out[zid] = niveau(m["water_level_cm"], m["alerte_level_cm"], m["precipitation_mm"])[0]
        return out
    return {zid: niveau(m["water_level_cm"], m["alerte_level_cm"], m["precipitation_mm"])[0] for zid in zones if (m := par_zone.get(zid, {}).get(sc))}


def zone_proche(lat, lon):
    """Quartier surveillé le plus proche d'un point GPS (formule de haversine) → (zone_id, km)."""
    def km(z):
        p1, p2 = math.radians(lat), math.radians(z["latitude"])
        a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(z["longitude"] - lon) / 2) ** 2
        return 12742 * math.asin(math.sqrt(a))
    zs = [z for z in zones_connues().values() if z.get("latitude") is not None]
    z = min(zs, key=km, default=None)
    return (z["zone_id"], round(km(z), 1)) if z else (None, None)


# ------------------------------------------------------------------ Dessins SVG
def pt_xy(z):
    """Quartiers d'une même commune : léger décalage pour qu'ils ne se superposent pas."""
    h = zlib.crc32(z["zone_id"].encode()) % 10007
    return z["latitude"] + ((h % 100) - 50) * 3e-3, z["longitude"] + (((h // 100) % 100) - 50) * 3e-3


def carte_svg(niv, sel, t):
    zs = [z for z in zones_connues().values() if z.get("latitude") is not None]
    if not zs:
        return f"<p class=muted>{t['nopt']}</p>"
    pts = {z["zone_id"]: pt_xy(z) for z in zs}
    la, lo = [p[0] for p in pts.values()], [p[1] for p in pts.values()]
    la0, la1, lo0, lo1 = min(la) - .35, max(la) + .35, min(lo) - .35, max(lo) + .35
    k = math.cos(math.radians((la0 + la1) / 2))
    W, H = 640, max(260, min(430, round(640 * (la1 - la0) / ((lo1 - lo0) * k))))
    X, Y = (lambda v: (v - lo0) / (lo1 - lo0) * W), (lambda v: H - (v - la0) / (la1 - la0) * H)
    g = "".join(f"<line x1='{X(v):.0f}' y1='0' x2='{X(v):.0f}' y2='{H}'/>" for v in range(math.ceil(lo0), int(lo1) + 1))
    g += "".join(f"<line x1='0' y1='{Y(v):.0f}' x2='{W}' y2='{Y(v):.0f}'/>" for v in range(math.ceil(la0), int(la1) + 1))
    reg = {}
    for z in zs:
        reg.setdefault(z["region"], []).append(pts[z["zone_id"]])
    noms = "".join(f"<text class=rg x='{X(sum(p[1] for p in v) / len(v)):.0f}' y='{Y(sum(p[0] for p in v) / len(v)) - 16:.0f}'>{esc(r).upper()}</text>" for r, v in reg.items())
    glow, dots = [], []
    for z in sorted(zs, key=lambda z: z["zone_id"] == sel):
        zid, n = z["zone_id"], niv.get(z["zone_id"], "?")
        x, y, c = X(pts[zid][1]), Y(pts[zid][0]), COUL[n]
        s = zid == sel
        glow.append(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='{26 if s else 17}' fill='{c}' opacity='{.28 if s else .16}'/>")
        ring = f"<circle class=ring cx='{x:.1f}' cy='{y:.1f}' r='11' style='stroke:{c}'/>" if s else ""
        dots.append(f"<g class=pt onclick=\"sunuPick('{esc(zid)}')\"><title>{esc(nom_zone(z))} · {t['n_' + n]}</title>{ring}"
                    f"<circle cx='{x:.1f}' cy='{y:.1f}' r='{6.5 if s else 4.5}' fill='{c}'/>"
                    + (f"<text class=sel x='{min(max(x, 70), W - 70):.1f}' y='{y - 17:.1f}'>{esc(z['quartier'])}</text>" if s else "") + "</g>")
    return (f"<svg class=map viewBox='0 0 {W} {H}' role=img><rect width='{W}' height='{H}' class=sea />"
            f"<g class=grid>{g}</g><text class=ocean transform='translate(16 {H - 14}) rotate(-90)' >OCÉAN ATLANTIQUE</text>{noms}{''.join(glow)}{''.join(dots)}</svg>")


def courbe_svg(zid, seuil, sc_actuel, t):
    ms = _dataset()[1].get(zid, {})
    serie = [(s, ms[s]["water_level_cm"]) for s in SCEN if s in ms]
    if not serie or not seuil:
        return f"<p class=muted>{t['nopt']}</p>"
    W, H, L, R, Tp, B = 560, 200, 34, 16, 18, 34
    top = max(max(v for _, v in serie), seuil) * 1.18
    X, Y = (lambda i: L + i * (W - L - R) / max(1, len(serie) - 1)), (lambda v: Tp + (1 - v / top) * (H - Tp - B))
    pts = [(X(i), Y(v)) for i, (_, v) in enumerate(serie)]
    ligne = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    aire = f"{L},{H - B} {ligne} {pts[-1][0]:.1f},{H - B}"
    cercles = "".join(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='{6 if s == sc_actuel else 4}' class='{'cur' if s == sc_actuel else 'dot'}'><title>{t['sc_' + s]} : {nombre(v)} cm</title></circle>" for (x, y), (s, v) in zip(pts, serie))
    vals = "".join(f"<text class=val x='{x:.1f}' y='{y - 11:.1f}'>{nombre(v)}</text>" for (x, y), (_, v) in zip(pts, serie))
    lab = "".join(f"<text class=ax x='{X(i):.1f}' y='{H - 12}'>{t['ss_' + s]}</text>" for i, (s, _) in enumerate(serie))
    return (f"<svg class=chart viewBox='0 0 {W} {H}'><defs><linearGradient id=ga x1=0 y1=0 x2=0 y2=1><stop offset=0 stop-color='#e11d48' stop-opacity=.25 />"
            f"<stop offset=1 stop-color='#e11d48' stop-opacity=0 /></linearGradient></defs>"
            f"<line class=thr x1='{L}' x2='{W - R}' y1='{Y(seuil):.1f}' y2='{Y(seuil):.1f}'/><text class=thrt x='{L + 4}' y='{Y(seuil) - 6:.1f}'>{t['seuil']} {nombre(seuil)} cm</text>"
            f"<polygon points='{aire}' fill='url(#ga)'/><polyline points='{ligne}' class=line />{cercles}{vals}{lab}</svg>")


def anneau(pct, couleur):
    c = 2 * math.pi * 26
    return (f"<svg class=ring2 viewBox='0 0 64 64'><circle cx=32 cy=32 r=26 class=rb /><circle cx=32 cy=32 r=26 class=rf style='stroke:{couleur};"
            f"stroke-dasharray:{c * min(pct, 100) / 100:.1f} {c:.1f}' transform='rotate(-90 32 32)'/><text x=32 y=36 text-anchor=middle class=rt>{pct}%</text></svg>")


ICONES = {"Elevé": "<path d='M12 3 2.5 20h19L12 3Zm0 6v5m0 3v.5' />", "Moyen": "<path d='M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Zm10-3a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z' />",
          "Faible": "<path d='m4 12.5 5 5L20 6.5' />", "?": "<path d='M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1 .9-1 1.7m0 3v.5' />"}
icone = lambda n: f"<svg viewBox='0 0 24 24' class=ico>{ICONES[n]}</svg>"


# ------------------------------------------------------------------ Rendu HTML du tableau de bord
def tableau(zid, sc, geo, l):
    """Renvoie (verdict, cartes chiffrées, carte, statistiques) pour le quartier choisi."""
    t, z = T[l], zones_connues().get(zid)
    if not z:
        return ("<div class=verdict><p class=muted>—</p></div>", "", "", "")
    m, src, note = mesure_zone(zid, sc)
    eau, seuil, pluie = (m or {}).get("water_level_cm"), (m or {}).get("alerte_level_cm"), (m or {}).get("precipitation_mm")
    niv, just = niveau(eau, seuil, pluie) if m else ("?", "")
    c = COUL[niv]
    pct = round(100 * float(eau) / float(seuil)) if m and seuil else 0
    pluie_pct = round(100 * float(pluie or 0) / 80)
    indice = max(pct, pluie_pct)  # même logique que assess_risk : le pire des deux critères décide
    bandeau = f"<div class=note>{t[note]}</div>" if note else ""
    source = (t["src_api"] if src == "api" else f"{t['src_ds']} « {t['sc_' + src.split(':')[1]]} »") if m else ""
    badge = (f"<span class='b {'real' if m.get('source') == 'real' else ''}'>{t['reel'] if m.get('source') == 'real' else t['simule']}</span>") if m else ""
    meta = f"<div class=meta>🕒 {dt(m['timestamp'])} · {source} · {badge}</div>" if m else ""
    etiquette = f" <span class=geo>{t['geolocalise']}</span>" if geo == zid else ""
    verdict = (f"{bandeau}<div class=verdict style='--lv:{c}'><div class=vico>{icone(niv)}</div><div class=vtxt><small>{t['question']}{etiquette}</small>"
               f"<h2><b>{t['rep_' + niv]}</b> • {esc(z['quartier'])} – {esc(z['commune'])}</h2><p>{t['c_' + niv]}</p></div>"
               f"<div class=vniv><small>{t['niv_alerte']}</small><b>{t['n_' + niv]}</b></div><div class=vpct title='max(eau / seuil, pluie / 80 mm)'>{indice}%</div></div>{meta}")
    pl_txt = t["p_crit"] if (pluie or 0) >= 80 else t["p_soutenue"] if (pluie or 0) >= 50 else t["p_faible"]
    kpis = (f"<div class=kpis style='--lv:{c}'>"
            f"<div class=kpi><div class=kh><small>{t['k_eau']}</small><i class=dot></i></div><b>{nombre(eau)}<em>cm</em></b><span>{t['k_eau_s'].format(s=nombre(seuil))}</span></div>"
            f"<div class=kpi><div class=kh><small>{t['k_pluie']}</small><span class=kic>🌧</span></div><b>{nombre(pluie)}<em>mm</em></b><span>{pl_txt}</span></div>"
            f"<div class='kpi kring'><div><div class=kh><small>{t['k_seuil']}</small></div><b>{pct}%</b><span>{t['k_seuil_s'].format(p=pct)}</span></div>{anneau(pct, c)}</div>"
            f"<div class=kpi><div class=kh><small>{t['k_lieu']}</small><span class=kic>📍</span></div><b class=small>{esc(z['commune'])}</b>"
            f"<span>{esc(z['region'])} · {t['k_lieu_s']}</span></div></div>")
    leg = "".join(f"<span style='--c:{COUL[k]}'>{t['n_' + k]}</span>" for k in ("Elevé", "Moyen", "Faible")) + f"<span style='--c:{COUL['?']}'>{t['nopt']}</span>"
    carte = (f"<div class=ch><div><h3>{t['carte_t']}</h3><p class=muted>{t['carte_s']}</p></div><div class=legend>{leg}</div></div>"
             f"{carte_svg(niveaux_carte(sc), zid, t)}")
    barre = lambda lab, v, txt, col: (f"<div class=fac><div><span>{lab}</span><b>{txt}</b></div><div class=bar><i style='width:{min(100, v)}%;background:{col}'></i></div></div>")
    ce = "#0ea5e9" if pct < 75 else "#f59e0b" if pct < 100 else "#e11d48"
    cp = "#10b981" if (pluie or 0) < 50 else "#f59e0b" if (pluie or 0) < 80 else "#e11d48"
    stats = (f"<div class=ch><div><h3>{t['stats_t']}</h3><p class=muted>{t['stats_s']}</p></div></div>"
             f"{courbe_svg(zid, seuil, src.split(':')[1] if ':' in src else None, t)}"
             f"<div class=ft>{t['facteurs']}</div>{barre(t['f_eau'], pct, f'{pct}% · {nombre(eau)} / {nombre(seuil)} cm', ce)}"
             f"{barre(t['f_pluie'], pluie_pct, f'{nombre(pluie)} / 80 mm', cp)}<p class=just>{esc(just)}</p>")
    return verdict, kpis, carte, stats


# ------------------------------------------------------------------ Alertes, notifications, signalements
badge_src = lambda x, t: f"<span class='b {'real' if x.get('source') == 'real' else ''}'>{t['reel'] if x.get('source') == 'real' else t['simule']}</span>"
card = lambda c, tag, titre, sous="", corps="", pied="", cl="": (
    f"<div class='card {cl}' style='--c:{c}'><span class=tag>{tag}</span><b>{esc(titre)}</b> <small>{sous}</small>{corps}<small>{pied}</small></div>")


def liste(items, t, notif=False):
    out = []
    for x in items:
        e, s = x.get("water_level_cm"), x.get("alerte_level_cm")
        corps = (f"<p>{esc(x['message'])}</p>" if notif else
                 f"<div class=bar><i style='width:{min(100, round(100 * e / s)) if e is not None and s else 0}%;background:#e11d48'></i></div><p>💧 {nombre(e)} cm / {t['seuil']} {nombre(s)} cm</p>")
        tag, c = (t["lue" if x["read"] else "nonlue"], "#94a3b8" if x["read"] else "#e11d48") if notif else (t["danger"], "#e11d48")
        out.append(card(c, tag, x["quartier"] or x["zone_id"], f"{esc(x.get('commune'))} · {esc(x.get('region'))}", corps,
                        f"{dt(x['timestamp'])} · {badge_src(x, t)}", "lue" if notif and x["read"] else ""))
    return "".join(out) or card("#0ea5e9", "—", t["rien"])


def liste_sig(zid, l):
    t = T[l]
    rs, err = signalements(zid) if zid else ([], None)
    ok = lambda r: r["verification_status"] == "verified"
    corps = "".join(card("#10b981" if ok(r) else "#f59e0b", t["verif" if ok(r) else "nonverif"], "", "", f"<p>{esc(r['description'])}</p>", f"{dt(r['timestamp'])} · {badge_src(r, t)}") for r in rs[:3])
    return f"<div class=ft>{t['sig_rec']}</div>{corps}" if corps else ""


def alertes_html(l):
    """(contenu de la fenêtre « Alertes & notifications », nombre non lues, étiquette de la cloche)."""
    t = T[l]
    (a, e1), (n, e2) = appel_api("GET", "/alerts"), appel_api("GET", "/notifications")
    da, notifs = dernieres((a or {}).get("alerts", [])), ((n or {}).get("notifications", []))[::-1]
    avert = f"<div class=note>{esc(e1 or e2)}</div>" if e1 or e2 else ""
    corps = (avert + f"<div class=ft>{t['recent_a']}</div>" + liste(da[:6], t) + f"<div class=ft>{t['recent_n']}</div>" + liste(notifs[:8], t, True))
    nl = (n or {}).get("unread") or 0
    return corps, (n or {}).get("unread"), f"🔔 {nl}" if nl else "🔔"


def maj_tout(zid, sc, geo, l):
    synchroniser()  # renvoie à l'API les signalements sauvegardés qu'elle aurait perdus
    v, k, c, s = tableau(zid, sc, geo, l)
    corps, nl, cloche = alertes_html(l)
    return v, k, c, s, corps, cloche, nl


# ------------------------------------------------------------------ Actions
def localiser(lat, lon, statut, l):
    t = T[l]
    if not statut:
        return gr.update(), gr.update()
    if statut != "ok" or lat is None or lon is None:
        gr.Warning(t.get("gps_" + statut, t["gps_unavailable"]))
        return gr.update(), gr.update()
    zid, d = zone_proche(float(lat), float(lon))
    if not zid:
        gr.Warning(t["gps_unavailable"])
        return gr.update(), gr.update()
    (gr.Info if d <= 60 else gr.Warning)(t["gps_ok" if d <= 60 else "gps_loin"].format(q=zones_connues()[zid]["quartier"], d=d))
    return gr.update(value=zid), zid


def choisir_carte(zid):
    """Clic sur un point de la carte : on change de quartier, puis on vide la case pour permettre un nouveau clic au même endroit."""
    return (gr.update(value=zid), gr.update(value="")) if zid in zones_connues() else (gr.update(), gr.update())


def signaler(zid, observe, commentaire, l):
    t = T[l]
    niv = t.get(observe, observe) if observe else ""
    msg = enregistrer_signalement(zid, f"Niveau d'eau observé : {niv}. {commentaire or ''}".strip()) if zid else "Erreur : choisissez un quartier."
    (gr.Warning if msg.startswith("Erreur") else gr.Info)(msg)
    return ("" if not msg.startswith("Erreur") else commentaire), liste_sig(zid, l)


def _jeton_agent():
    telephone = os.getenv("SUNU_AGENT_TELEPHONE")
    mot_de_passe = os.getenv("SUNU_AGENT_MOT_DE_PASSE")
    if not telephone or not mot_de_passe:
        return None
    compte, err = appel_api("POST", "/connexion", corps={"telephone": telephone, "mot_de_passe": mot_de_passe})
    if err:
        print(f"Demande d'aide, connexion : {err}")
        return None
    return compte["token"]


def _enregistrer_aide(zid, description, position, session=None):
    """Renvoie (numéro, envoyée avec le compte de la personne) ; numéro None en cas d'échec."""
    zone = zones_connues().get(zid)
    if not zone:
        return None, False
    lieu, err = appel_api("GET", "/outils/location", quartier=zone["quartier"])
    if err:
        print(f"Demande d'aide, quartier : {err}")
        return None, False
    corps = {"quartier_id": lieu["quartier_id"], "description": description, **position}
    for personnel in ([True, False] if session else [False]):
        jeton = session["jeton"] if personnel else _jeton_agent()
        if not jeton:
            continue
        try:
            r = requests.post(API + "/demandes-assistance", timeout=5,
                              headers={"Authorization": f"Bearer {jeton}"}, json=corps)
            # Session expirée : la demande part quand même avec le compte de l'agent.
            if personnel and r.status_code == 401:
                continue
            r.raise_for_status()
            return r.json()["demande_id"], personnel
        except (requests.exceptions.RequestException, ValueError, KeyError) as e:
            print(f"Demande d'aide, envoi : {e}")
            return None, False
    return None, False


def _carte(texte_, couleur="#e11d48"):
    return f"<p class=card style='--c:{couleur}'><b>{html.escape(texte_)}</b></p>"


def etat_compte(session, l):
    t = T[l]
    if not session:
        return _carte(t["cpt_non"], "#94a3b8")
    return _carte(t["cpt_ok"].format(n=session["nom"], t=session["telephone"]), "#10b981")


def se_connecter(telephone, mot_de_passe, l):
    """Renvoie (session, message, champ mot de passe vidé)."""
    telephone = "".join((telephone or "").split())
    try:
        r = requests.post(API + "/connexion", json={"telephone": telephone, "mot_de_passe": mot_de_passe or ""}, timeout=5)
        if r.status_code in (401, 422):
            return None, _carte(T[l]["cpt_401"]), ""
        r.raise_for_status()
        jeton = r.json()["token"]
        moi = requests.get(API + "/moi", headers={"Authorization": f"Bearer {jeton}"}, timeout=5)
        moi.raise_for_status()
        session = {"jeton": jeton, "nom": moi.json()["nom"], "telephone": moi.json()["telephone"]}
    except (requests.exceptions.RequestException, ValueError, KeyError) as e:
        print(f"Connexion : {e}")
        return None, _carte(T[l]["cpt_panne"]), ""
    return session, etat_compte(session, l), ""


def creer_compte(nom, telephone, mot_de_passe, zid, l):
    telephone = "".join((telephone or "").split())
    zone = zones_connues().get(zid)
    lieu = appel_api("GET", "/outils/location", quartier=zone["quartier"])[0] if zone else None
    try:
        r = requests.post(API + "/inscription", timeout=5, json={
            "nom": (nom or "").strip(), "telephone": telephone, "mot_de_passe": mot_de_passe or "",
            "quartier_id": lieu["quartier_id"] if lieu else None})
        if r.status_code in (409, 422):
            return None, _carte(T[l]["cpt_409" if r.status_code == 409 else "cpt_champs"]), mot_de_passe
        r.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"Inscription : {e}")
        return None, _carte(T[l]["cpt_panne"]), mot_de_passe
    return se_connecter(telephone, mot_de_passe, l)


def demander_aide(zid, telephone, description, lat, lon, statut, l, session=None):
    t = T[l]
    gps = statut == "ok" and lat is not None and lon is not None
    position = {"latitude": float(lat), "longitude": float(lon)} if gps else {}
    telephone = " ".join((telephone or "").split())[:30]
    description = (description or "").strip() or "Demande d'aide sans description"
    # Le numéro passe en tête de la description : un numéro mal saisi ne doit jamais bloquer une demande.
    if telephone:
        description = f"Rappeler au {telephone}. {description}"
    description = description[:5000]
    numero, personnel = _enregistrer_aide(zid, description, position, session)
    if numero is None:
        return f"<p class=card style='--c:#e11d48'><b>{t['aide_echec']}</b></p>"
    return (f"<p class=card style='--c:#f59e0b'><b>{t['aide_ok'].format(n=numero)}</b>"
            f"<small>{t['aide_gps' if gps else 'aide_sans_gps']}</small>"
            + ("" if telephone or personnel else f"<small>{t['aide_sans_tel']}</small>") + "</p>")


def texte(c):
    return c if isinstance(c, str) else " ".join(map(texte, c)) if isinstance(c, list) else c.get("text", "") if isinstance(c, dict) else str(c)


ETAPES = {
    "regle_urgence": "règle de sécurité (mots de danger)",
    "demander_assistance": "demande d'aide",
    "classifieur_urgence": "classifieur d'urgence",
    "modele_risque": "modèle de risque (expérimental)",
    "evaluer_risque_inondation": "évaluation du risque (règles à seuils)",
    "analyser_situation": "analyse du quartier",
    "get_meteo_quartier": "météo Open-Meteo",
    "rechercher_zones_proches": "quartiers proches",
    "consulter_alertes": "lecture des alertes",
    "consulter_notifications": "lecture des notifications",
    "marquer_notification_lue": "notification marquée lue",
    "enregistrer_signalement": "enregistrement d'un signalement",
    "consulter_signalements": "lecture des signalements",
    "consulter_donnees_inondation": "données de la zone",
    "heure_dakar": "heure de Dakar",
    "wikipedia": "Wikipédia",
    "chercher_dans_documents": "recherche dans les documents",
}


def etapes(utilises, rep=""):
    """Ligne montrant les outils réellement appelés. Le préfixe « _🔧 » est retiré de l'historique par envoyer()."""
    if not utilises:
        # Rien à montrer, sauf le refus d'une demande d'aide, qui est une décision.
        if rep.startswith(("Aucune demande enregistrée", "No request saved")):
            return "\n\n_🔧 Décision : demande d'aide annulée_"
        return ""
    simule = "simul" in rep.lower()
    noms = []
    for n in utilises:
        nom = ETAPES.get(n, n.replace("_", " "))
        if simule and n in ("evaluer_risque_inondation", "analyser_situation"):
            nom += " · niveau d'eau SIMULÉ"
        noms.append(nom)
    decision = ""
    if {"regle_urgence", "classifieur_urgence"} & set(utilises):
        decision = "danger humain, appeler le 18"
    elif "demander_assistance" in utilises:
        echec = "PAS été enregistrée" in rep or "NOT saved" in rep
        decision = "échec de l'enregistrement, appeler le 18" if echec else "demande enregistrée, secours non prévenus"
    elif {"evaluer_risque_inondation", "analyser_situation"} & set(utilises):
        decision = "informer, aucune alerte envoyée"
    return f"\n\n_🔧 Étapes : {' → '.join(noms)}" + (f" · Décision : {decision}" if decision else "") + "_"


def envoyer(message, hist, zid, l, session=None):
    message, hist = texte(message).strip(), hist or []
    if not message:
        return hist, ""
    z = zones_connues().get(zid, {})
    passe = [{"role": m["role"], "content": texte(m["content"]).split("\n\n_🔧")[0]} for m in hist if m.get("role") in ("user", "assistant")]
    ctx = f"\n[Quartier affiché dans l'interface : {z.get('quartier')} ({z.get('commune')}), zone_id {zid}]" if z else ""
    rep, utilises = repondre(message + ctx, passe, langue=l, jeton=session["jeton"] if session else None)
    return hist + [{"role": "user", "content": message}, {"role": "assistant", "content": rep + etapes(utilises, rep)}], ""


def suggestion(i, hist, zid, l, session=None):
    z = zones_connues().get(zid, {})
    return envoyer(T[l][f"q{i}"].format(z=z.get("quartier", "")), hist, zid, l, session)


def marquer_tout():
    for x in (appel_api("GET", "/notifications")[0] or {}).get("notifications", []):
        if not x["read"]:
            marquer_notification_lue(x["notification_id"])


# ------------------------------------------------------------------ JavaScript navigateur
GPS_JS = """() => new Promise(r => {
  if (!window.isSecureContext || !navigator.geolocation) return r([null, null, 'insecure']);
  navigator.geolocation.getCurrentPosition(p => r([p.coords.latitude, p.coords.longitude, 'ok']),
    e => r([null, null, ['', 'denied', 'unavailable', 'timeout'][e.code] || 'unavailable']), {enableHighAccuracy: true, timeout: 10000, maximumAge: 0});
})"""
fermer = lambda i: f"() => {{ document.querySelector('#{i}').classList.remove('open'); }}"
ouvrir = lambda i: f"() => {{ document.querySelector('#{i}').classList.add('open'); }}"
BASCULE_CHAT = "() => { document.querySelector('#chatpanel').classList.toggle('open'); }"
THEME_JS = "() => { const d = document.body.classList.toggle('dark'); document.documentElement.classList.toggle('dark', d); try { localStorage.setItem('sunu_theme', d ? 'dark' : 'light'); } catch (e) {} }"
SAVE_LANG_JS = "(l) => { try { localStorage.setItem('sunu_lang', l); } catch (e) {} }"
LOAD_JS = """() => {
  let l = 'fr';
  try { l = localStorage.getItem('sunu_lang') || 'fr'; const d = localStorage.getItem('sunu_theme') === 'dark'; document.body.classList.toggle('dark', d); document.documentElement.classList.toggle('dark', d); } catch (e) {}
  if (!window._sunuInit) {
    window._sunuInit = true;
    window.sunuPick = (id) => {
      const el = document.querySelector('#pick textarea, #pick input'); if (!el) return;
      const proto = el.tagName == 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, id); el.dispatchEvent(new Event('input', {bubbles: true}));
    };
    document.addEventListener('click', e => { if (e.target.classList && e.target.classList.contains('overlay')) e.target.classList.remove('open'); });
  }
  return l;
}"""
ALERT_JS = """(n) => {
  const prev = window._sunuN; if (n == null) return; window._sunuN = n; if (prev === undefined || n <= prev) return;
  const d = document.createElement('div'); d.className = 'toast'; d.textContent = '🔔 +' + (n - prev); document.body.appendChild(d); setTimeout(() => d.remove(), 5000);
}"""

# ------------------------------------------------------------------ Style
CSS = """
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
:root,.gradio-container{--bg1:#e8f0f8;--bg2:#f5f8fc;--card:#fff;--card2:#f4f8fb;--ink:#0f172a;--mut:#64748b;--line:#e3eaf2;--acc:#0b7bb0;--acc2:#38bdf8;--accs:#e0f2fb;--field:#f3f7fa;--sh:0 8px 30px rgba(15,23,42,.07);--over:rgba(15,23,42,.42);--bubble:#eef4f8;--lvs:.10}
.dark,.dark .gradio-container,.gradio-container.dark{--bg1:#070d1a;--bg2:#0b1426;--card:#0e182e;--card2:#12203b;--ink:#e6edf7;--mut:#94a3b8;--line:#1e2c4d;--acc:#22d3ee;--acc2:#38bdf8;--accs:#0e3a52;--field:#0a1224;--sh:0 8px 30px rgba(0,0,0,.35);--over:rgba(2,6,16,.62);--bubble:#13203d;--lvs:.16}
:root,.dark,body,.gradio-container,.gradio-container.dark{
  --body-background-fill:var(--bg1);--background-fill-primary:var(--card);--background-fill-secondary:var(--card2);--block-background-fill:transparent;--panel-background-fill:transparent;
  --block-border-color:transparent;--block-border-width:0px;--border-color-primary:var(--line);--border-color-accent:var(--acc);--block-shadow:none;--block-label-background-fill:transparent;
  --body-text-color:var(--ink);--body-text-color-subdued:var(--mut);--block-label-text-color:var(--mut);--block-title-text-color:var(--mut);--color-accent:var(--acc);--link-text-color:var(--acc);
  --input-background-fill:var(--field);--input-background-fill-focus:var(--field);--input-border-color:var(--line);--input-border-color-focus:var(--acc);--input-shadow-focus:0 0 0 3px #38bdf833;--input-border-width:1px;
  --checkbox-label-background-fill:transparent;--button-large-radius:14px;--button-medium-radius:14px;--button-small-radius:99px;--input-radius:14px;--radius-lg:14px;--shadow-drop:none;
  --button-primary-background-fill:var(--acc);--button-primary-background-fill-hover:var(--acc2);--button-primary-text-color:#fff;--button-primary-border-color:transparent;
  --button-secondary-background-fill:var(--card);--button-secondary-background-fill-hover:var(--accs);--button-secondary-text-color:var(--ink);--button-secondary-border-color:var(--line);
  --neutral-50:#f8fafc;--neutral-100:#f1f5f9;--neutral-200:#e2e8f0;--neutral-300:#cbd5e1;--neutral-400:#94a3b8;--neutral-500:#64748b;--neutral-600:#475569;
  --primary-300:#7dd3fc;--primary-400:#38bdf8;--primary-500:#0ea5e9;--primary-600:#0b7bb0;--primary-700:#0369a1}
html,body{background:var(--bg1) linear-gradient(160deg,var(--bg1),var(--bg2)) fixed!important;min-height:100vh}.gradio-container,.app,.main,.wrap,gradio-app{background:transparent!important;color:var(--ink)!important}.app,.main{padding:0!important}
.gradio-container{font-family:'Plus Jakarta Sans',system-ui,-apple-system,'Segoe UI',sans-serif!important;max-width:1280px!important;margin:auto!important;padding:16px 18px 110px!important}
footer,.cache{display:none!important}.gradio-container .block{border:0!important;box-shadow:none!important}
*{scrollbar-width:thin}.muted{color:var(--mut);margin:2px 0 0;font-size:.82rem}
/* ----- Barre du haut ----- */
.topbar{background:var(--card)!important;border:1px solid var(--line)!important;border-radius:26px!important;box-shadow:var(--sh);padding:14px 20px!important;gap:12px!important;align-items:center!important;flex-wrap:wrap!important;margin-bottom:16px}
.topbar>*{flex:0 0 auto!important;min-width:0!important;width:auto!important}
.brand{display:flex;align-items:center;gap:12px;flex-wrap:wrap;padding-right:6px}.brand h1{margin:0!important;font-size:1.65rem!important;font-weight:800!important;letter-spacing:-.3px;color:var(--ink)!important;border:0!important}.brand h1 span{color:var(--acc)!important;background:none!important;border:0!important;padding:0!important;font-size:inherit!important}
.pill{display:inline-flex;align-items:center;gap:7px;padding:5px 13px;border-radius:99px;font-size:.76rem;font-weight:700;color:var(--acc);background:var(--accs);border:1px solid #38bdf844}.pill:before{content:"";width:7px;height:7px;border-radius:50%;background:var(--acc2)}
.zone{min-width:250px!important}.zone .wrap,.zone input{border-radius:14px!important;font-weight:600!important}
.zone input{background:var(--field)!important;color:var(--ink)!important}
.seg .wrap{display:flex!important;gap:2px!important;flex-wrap:nowrap!important;background:var(--card2);border:1px solid var(--line);border-radius:14px;padding:4px}
.seg label{border:0!important;background:transparent!important;border-radius:10px!important;padding:7px 13px!important;font-weight:700;font-size:.8rem;color:var(--mut)!important;cursor:pointer;box-shadow:none!important;transition:.2s}
.seg label.selected{background:var(--card)!important;color:var(--acc)!important;box-shadow:0 2px 8px rgba(15,23,42,.12)!important}.seg input{display:none!important}
.seg label span{margin:0!important}
.btn-sig,.btn-sig button{background:#fff1f2!important;color:#e11d48!important;border:1px solid #fecdd3!important;font-weight:700!important;border-radius:14px!important}
.dark .btn-sig,.dark .btn-sig button{background:#3b1220!important;border-color:#7f1d3a!important;color:#fda4af!important}
.ibtn,.ibtn button{width:46px!important;min-width:46px!important;height:46px;padding:0!important;border-radius:14px!important;background:var(--accs)!important;border:1px solid #38bdf833!important;color:var(--acc)!important;font-size:1.1rem}
.themebtn,.themebtn button{background:var(--card2)!important;color:var(--mut)!important;font-size:0!important}.themebtn:before,.themebtn button:before{content:'🌙';font-size:1.15rem}.dark .themebtn:before,.dark .themebtn button:before{content:'☀️'}
/* ----- Verdict ----- */
.verdict{position:relative;display:flex;align-items:center;gap:18px;flex-wrap:wrap;padding:22px 26px;border-radius:26px;border:1px solid color-mix(in srgb,var(--lv) 45%,transparent);
  background:repeating-linear-gradient(-22deg,color-mix(in srgb,var(--lv) calc(var(--lvs)*100%),transparent) 0 14px,transparent 14px 34px),var(--card);box-shadow:var(--sh);animation:in .5s}
.vico{width:64px;height:64px;border-radius:20px;display:grid;place-items:center;background:color-mix(in srgb,var(--lv) 16%,var(--card));color:var(--lv)}
.ico{width:32px;height:32px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.vtxt{flex:1;min-width:230px}.vtxt small{font-size:.72rem;font-weight:700;letter-spacing:.8px;color:var(--mut)}.vtxt h2{margin:3px 0 4px!important;font-size:1.85rem!important;font-weight:800!important;color:var(--ink)!important;line-height:1.15!important;border:0!important}.vtxt h2 b{color:var(--lv)!important;margin-right:4px}
.vtxt p{margin:0;color:var(--mut);font-size:.95rem;max-width:760px}.geo{margin-left:6px;padding:2px 10px;border-radius:99px;background:var(--accs);color:var(--acc);font-size:.7rem;letter-spacing:0}
.vniv{text-align:right}.vniv small{display:block;font-size:.68rem;font-weight:700;letter-spacing:.8px;color:var(--mut)}.vniv b{font-size:1.25rem;color:var(--lv)}
.vpct{padding:12px 20px;border-radius:18px;background:var(--lv);color:#fff;font-size:1.9rem;font-weight:800;box-shadow:0 10px 24px color-mix(in srgb,var(--lv) 40%,transparent)}
.meta{margin:8px 6px 0;font-size:.78rem;color:var(--mut)}.note{margin:0 0 10px;padding:9px 14px;border-radius:14px;background:#fef3c7;color:#92400e;font-size:.84rem;font-weight:600}.dark .note{background:#3a2a0a;color:#fcd34d}
.b{padding:1px 9px;border-radius:99px;font-size:.66rem;font-weight:700;border:1px solid #f59e0b;color:#d97706}.b.real{border-color:#10b981;color:#059669}
/* ----- Cartes chiffrées ----- */
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin-top:14px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:22px;padding:18px 20px;box-shadow:var(--sh);transition:.25s;animation:in .5s}.kpi:hover{transform:translateY(-3px)}
.kh{display:flex;justify-content:space-between;align-items:center}.kh small{font-size:.7rem;font-weight:700;letter-spacing:.8px;color:var(--mut)}.kh .dot{width:9px;height:9px;border-radius:50%;background:var(--lv)}.kic{color:var(--acc)}
.kpi b{display:block;margin:8px 0 2px;font-size:2.15rem;font-weight:800;color:var(--ink);line-height:1.1}.kpi b em{font-style:normal;font-size:1rem;color:var(--acc);margin-left:6px;font-weight:700}.kpi b.small{font-size:1.5rem;margin-top:12px}
.kpi>span,.kring span{font-size:.82rem;color:var(--mut)}.kring{display:flex;align-items:center;justify-content:space-between;gap:8px}.kring b{font-size:2.15rem}
.ring2{width:74px;height:74px}.ring2 .rb{fill:none;stroke:var(--line);stroke-width:7}.ring2 .rf{fill:none;stroke-width:7;stroke-linecap:round}.ring2 .rt{font-size:15px;font-weight:800;fill:var(--ink)}
/* ----- Carte et statistiques ----- */
.panelc{background:var(--card)!important;border:1px solid var(--line)!important;border-radius:26px!important;box-shadow:var(--sh);padding:20px 22px!important}
.ch{display:flex;justify-content:space-between;align-items:flex-start;gap:10px;flex-wrap:wrap;margin-bottom:10px}.ch h3{margin:0!important;font-size:1.1rem!important;font-weight:800!important;color:var(--ink)!important}
.legend{display:flex;gap:12px;flex-wrap:wrap;font-size:.76rem;font-weight:600;color:var(--mut)}.legend span:before{content:"";display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--c);margin-right:5px}
.map{width:100%;height:auto;border-radius:18px;display:block}.map .sea{fill:var(--card2)}.map .grid line{stroke:var(--line);stroke-width:1}
.map .rg{font-size:9px;font-weight:700;letter-spacing:1.2px;fill:var(--mut);opacity:.75;text-anchor:middle}.map .ocean{font-size:9px;letter-spacing:3px;fill:var(--mut);opacity:.6;font-weight:700}
.map .pt{cursor:pointer}.map .pt circle:not(.ring){transition:r .15s}.map .pt:hover circle:not(.ring){r:7}.map .ring{fill:none;stroke-width:2.5;animation:pl 1.8s infinite}.map .sel{font-size:12px;font-weight:800;fill:var(--ink);text-anchor:middle;paint-order:stroke;stroke:var(--card);stroke-width:4px}
@keyframes pl{0%{opacity:1;r:9}100%{opacity:0;r:24}}
.pills{margin-top:12px}.pills .wrap{display:flex!important;flex-wrap:wrap!important;gap:4px!important;background:var(--card2);border:1px solid var(--line);border-radius:16px;padding:4px}
.pills label{flex:1 1 auto;justify-content:center;border:0!important;background:transparent!important;border-radius:12px!important;padding:8px 10px!important;font-weight:700;font-size:.76rem;color:var(--mut)!important;cursor:pointer;box-shadow:none!important;transition:.2s}
.pills label.selected{background:var(--acc)!important;color:#fff!important;box-shadow:0 6px 16px #0b7bb044!important}.pills input{display:none!important}.pills label span{margin:0!important}
.pills>label>span,.pills .block-title,.seg .block-title{display:none!important}
.chart{width:100%;height:auto;display:block;margin:6px 0}.chart .line{fill:none;stroke:#e11d48;stroke-width:2.5;stroke-linejoin:round}.chart .thr{stroke:var(--mut);stroke-dasharray:5 5;opacity:.7}
.chart .thrt{font-size:10px;fill:var(--mut);text-anchor:start;font-weight:600}.chart .dot{fill:var(--card);stroke:#e11d48;stroke-width:2}.chart .cur{fill:#e11d48;stroke:var(--card);stroke-width:3}
.chart .val{font-size:10.5px;font-weight:700;fill:var(--ink);text-anchor:middle}.chart .ax{font-size:10px;fill:var(--mut);text-anchor:middle;font-weight:600}
.ft{margin:14px 0 8px;font-size:.7rem;font-weight:800;letter-spacing:.9px;color:var(--mut)}
.fac>div:first-child{display:flex;justify-content:space-between;font-size:.86rem;font-weight:600;margin-top:10px}.fac b{color:var(--ink)}
.bar{height:8px;border-radius:9px;background:var(--card2);overflow:hidden;margin-top:6px}.bar i{display:block;height:100%;border-radius:9px;transition:width .6s}.just{margin:14px 0 0;font-size:.82rem;color:var(--mut);line-height:1.5}
/* ----- En-têtes de fenêtres ----- */
.hdr{display:flex!important;flex-wrap:nowrap!important;align-items:center!important;gap:8px!important}.hdr>*{min-width:0!important;flex:0 0 auto!important;width:auto!important}.hdr>.grow{flex:1 1 auto!important}
.x{flex:0 0 38px!important}
.chatpanel button[aria-label^=Copy],.chatpanel .message-buttons{display:none!important}
.mcard .form,.mcard .block{background:transparent!important;border:0!important}
.topbar>*{max-width:100%}
/* ----- Fenêtres (accueil, signalement, alertes) ----- */
.overlay{position:fixed!important;inset:0!important;z-index:1000;display:none!important;align-items:center!important;justify-content:center!important;background:var(--over)!important;backdrop-filter:blur(7px);border:0!important;padding:16px!important}
.overlay.open{display:flex!important;animation:fade .2s}
.mcard{background:var(--card)!important;border:1px solid var(--line)!important;border-radius:28px!important;box-shadow:0 30px 80px rgba(0,0,0,.28);padding:26px 28px!important;width:min(460px,94vw)!important;flex:0 0 auto!important;max-height:90vh;overflow:auto;gap:12px!important}
.mcard.large{width:min(620px,94vw)!important}.accueil{text-align:center;align-items:stretch}.accueil h2{margin:10px 0 6px!important;font-size:2.2rem!important;font-weight:800!important;color:var(--ink)!important;border:0!important}.accueil h2 span{color:var(--acc)!important}
.accueil p{color:var(--mut);margin:0 0 6px;line-height:1.55}.accueil .small{font-size:.78rem;opacity:.85}
.bigbtn,.bigbtn button{min-height:54px!important;font-size:1.05rem!important;font-weight:800!important;border-radius:16px!important;background:var(--acc)!important;color:#fff!important;border:0!important;box-shadow:0 12px 28px color-mix(in srgb,var(--acc) 35%,transparent)!important}
.ghost,.ghost button{background:transparent!important;color:var(--ink)!important;border:0!important;font-weight:700!important;box-shadow:none!important}
.red,.red button{background:#e11d48!important;color:#fff!important;border:0!important;font-weight:800!important;min-height:50px!important;border-radius:16px!important;box-shadow:0 12px 26px #e11d4840!important}
.btn-aide,.btn-aide button{background:#e11d48!important;color:#fff!important;border:0!important;font-weight:800!important;border-radius:14px!important;width:auto!important;min-width:0!important;flex:0 0 auto!important}
.mtitle{display:flex;justify-content:space-between;align-items:center}.mtitle h3{margin:0!important;font-size:1.3rem!important;font-weight:800!important;color:var(--ink)!important}
.x,.x button{width:38px!important;min-width:38px!important;height:38px;padding:0!important;border-radius:12px!important;background:var(--card2)!important;color:var(--mut)!important;border:0!important;font-size:1rem}
.mcard label span,.mcard .block-title{color:var(--mut)!important;font-weight:700!important;font-size:.82rem!important}
.mcard input,.mcard textarea,.mcard select{background:var(--field)!important;color:var(--ink)!important;border-radius:14px!important}
.card{margin:8px 0;padding:12px 14px;border:1px solid var(--line);border-left:6px solid var(--c);border-radius:16px;background:var(--card2);color:var(--ink)}.card p{margin:6px 0}.card small{color:var(--mut);display:block}.card.lue{opacity:.55}
.tag{float:right;padding:2px 10px;border-radius:99px;font-size:.68rem;font-weight:800;color:#fff;background:var(--c)}
/* ----- Assistant Sunu flottant ----- */
.fab,.fab button{position:fixed!important;right:26px;bottom:26px;z-index:900;height:54px;padding:0 24px!important;border-radius:99px!important;font-weight:800!important;font-size:1rem!important;background:var(--acc)!important;color:#fff!important;border:0!important;box-shadow:0 14px 34px color-mix(in srgb,var(--acc) 45%,transparent)!important}
.fab{width:auto!important;min-width:0!important}.fab button{position:static!important}
.chatpanel{position:fixed!important;right:26px;bottom:92px;z-index:950;width:min(390px,94vw)!important;height:min(560px,72vh);display:none!important;flex-direction:column;background:var(--card)!important;border:1px solid var(--line)!important;border-radius:26px!important;box-shadow:0 30px 70px rgba(0,0,0,.25);padding:14px!important;gap:8px!important;overflow:hidden}
.chatpanel.open{display:flex!important;animation:in .25s}
.chath{display:flex;align-items:center;gap:10px;font-weight:800;color:var(--ink)}.chath i{width:9px;height:9px;border-radius:50%;background:#10b981}.chath small{display:block;font-weight:500;color:var(--mut);font-size:.72rem}
.chatpanel .bubble-wrap,.chatpanel .chatbot,.chatpanel .wrapper{background:transparent!important}
.chatpanel .message{border-radius:18px!important;font-size:.9rem;line-height:1.5;padding:10px 14px!important;border:0!important}
.chatpanel .bot .message,.chatpanel .message.bot{background:var(--bubble)!important;color:var(--ink)!important}
.chatpanel .user .message,.chatpanel .message.user{background:var(--acc)!important;color:#fff!important}
.chatpanel .placeholder-content,.chatpanel .placeholder{color:var(--mut)!important;font-size:.88rem}
.chatpanel .message *{color:inherit}.chatpanel .avatar-container{display:none}
.chips{gap:6px!important;flex-wrap:wrap!important}.chip,.chip button{border-radius:99px!important;background:var(--card)!important;border:1px solid var(--line)!important;color:var(--ink)!important;font-size:.78rem!important;font-weight:600!important;padding:5px 12px!important;min-width:0!important}
.chips>*{flex:0 0 auto!important;min-width:0!important;width:auto!important}.chip:hover,.chip button:hover{background:var(--accs)!important;border-color:var(--acc)!important}
.chatin{gap:8px!important;align-items:center!important;flex-wrap:nowrap!important}.chatin textarea,.chatin input{border-radius:99px!important;background:var(--card)!important;border:1px solid var(--line)!important;padding:12px 16px!important}
.send,.send button{width:46px!important;min-width:46px!important;height:46px;padding:0!important;border-radius:50%!important;background:var(--acc)!important;color:#fff!important;border:0!important;font-size:1.05rem}
.toast{position:fixed;right:22px;top:22px;z-index:9999;padding:14px 20px;border-radius:16px;color:#fff;font-weight:700;background:var(--acc);box-shadow:0 14px 40px #0b7bb066;animation:in .4s}
@keyframes in{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}@keyframes fade{from{opacity:0}to{opacity:1}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
@media(max-width:760px){.gradio-container{padding:10px 10px 100px!important}.topbar{padding:12px!important}.zone{min-width:100%!important}.vtxt h2{font-size:1.4rem}.vpct{font-size:1.4rem;padding:8px 14px}.vniv{text-align:left}.fab,.fab button{right:14px;bottom:14px}.chatpanel{right:10px;bottom:80px}}
"""

# ------------------------------------------------------------------ Interface
REG = []  # (composant, fonction langue → mise à jour) : traduit toute l'interface d'un coup


def reg(comp, fn):
    REG.append((comp, fn))
    return comp


lab = lambda comp, k: reg(comp, lambda l: gr.update(label=T[l][k]))
val = lambda comp, k: reg(comp, lambda l: gr.update(value=T[l][k]))
ZONE0 = zone_par_defaut()
SC0 = "direct"  # sans mesure en direct, chaque quartier affiche son propre scénario simulé
choix_sc = lambda l: [(T[l]["sc_direct"], "direct")] + [(T[l]["sc_" + s], s) for s in SCEN]
choix_obs = lambda l: [(T[l][o], o) for o in OBS]
entete = lambda l: f"<div class=brand><h1>Sunu<span>Alert</span></h1><span class=pill>{T[l]['badge_demo']}</span></div>"
chat_titre = lambda l: f"<div class=chath><i></i><div>{T[l]['chat_t']}<small>{MODELE}</small></div></div>"
accueil_h = lambda l: f"<h2>Sunu<span>Alert</span></h2><p>{T[l]['acc_p']}</p>"
titre_modal = lambda k: (lambda l: f"<div class=mtitle><h3>{T[l][k]}</h3></div>")

with gr.Blocks(title="SunuAlert") as demo:
    gr.HTML(f"<style>{CSS}</style>")
    geo, n_nl = gr.State(None), gr.Number(elem_classes="cache")
    lat, lon, statut = gr.Number(elem_classes="cache"), gr.Number(elem_classes="cache"), gr.Textbox(elem_classes="cache")
    pick = gr.Textbox(elem_id="pick", elem_classes="cache")

    # --- Fenêtre d'accueil
    with gr.Column(elem_id="accueil", elem_classes="overlay open"):
        with gr.Column(elem_classes="mcard accueil"):
            gr.HTML(f"<span class=pill>{T['fr']['badge_demo']}</span>")
            reg(gr.HTML(accueil_h("fr")), lambda l: gr.update(value=accueil_h(l)))
            btn_geo = reg(gr.Button("📍 " + T["fr"]["acc_geo"], elem_classes="bigbtn"), lambda l: gr.update(value="📍 " + T[l]["acc_geo"]))
            btn_man = val(gr.Button(T["fr"]["acc_man"], elem_classes="ghost"), "acc_man")
            reg(gr.HTML(f"<p class=small>{T['fr']['acc_note']}</p>"), lambda l: gr.update(value=f"<p class=small>{T[l]['acc_note']}</p>"))

    # --- Barre du haut
    with gr.Row(elem_classes="topbar"):
        reg(gr.HTML(entete("fr")), lambda l: gr.update(value=entete(l)))
        zone = gr.Dropdown(CHOIX_ZONES, value=ZONE0, filterable=True, show_label=False, container=False, elem_classes="zone")
        lang = gr.Radio([("FR", "fr"), ("WO", "wo"), ("EN", "en")], value="fr", show_label=False, container=False, elem_classes="seg")
        btn_sig = reg(gr.Button("⚠ " + T["fr"]["signaler"], elem_classes="btn-sig"), lambda l: gr.update(value="⚠ " + T[l]["signaler"]))
        btn_aide = reg(gr.Button("🆘 SOS", elem_classes="btn-aide"), lambda l: gr.update(value="🆘 SOS"))
        btn_cpt = gr.Button("👤", elem_classes="ibtn", visible=False)
        btn_loc = gr.Button("📍", elem_classes="ibtn")
        btn_theme = gr.Button(" ", elem_classes="ibtn themebtn")
        btn_bell = gr.Button("🔔", elem_classes="ibtn")

    # --- Tableau de bord
    html_verdict, html_kpis = gr.HTML(), gr.HTML()
    with gr.Row(equal_height=False):
        with gr.Column(scale=1, elem_classes="panelc"):
            html_carte = gr.HTML()
            sc = lab(gr.Radio(choix_sc("fr"), value=SC0, show_label=False, container=False, elem_classes="pills"), "vue")
            reg(sc, lambda l: gr.update(choices=choix_sc(l)))
        with gr.Column(scale=1, elem_classes="panelc"):
            html_stats = gr.HTML()
    reg(gr.HTML(f"<p class=muted style='text-align:center;margin-top:14px'>⚠️ {T['fr']['avert']}</p>"), lambda l: gr.update(value=f"<p class=muted style='text-align:center;margin-top:14px'>⚠️ {T[l]['avert']}</p>"))

    # --- Fenêtre « Signaler une inondation »
    with gr.Column(elem_id="sigmodal", elem_classes="overlay"):
        with gr.Column(elem_classes="mcard"):
            with gr.Row(elem_classes="hdr"):
                reg(gr.HTML(titre_modal("sig_t")("fr"), elem_classes="grow"), lambda l: gr.update(value=titre_modal("sig_t")(l)))
                x_sig = gr.Button("✕", elem_classes="x")
            sig_zone = lab(gr.Dropdown(CHOIX_ZONES, value=ZONE0, label=T["fr"]["sig_zone"], filterable=True), "sig_zone")
            sig_niv = reg(gr.Dropdown(choix_obs("fr"), value="o1", label=T["fr"]["sig_niv"]), lambda l: gr.update(label=T[l]["sig_niv"], choices=choix_obs(l)))
            sig_com = reg(gr.Textbox(label=T["fr"]["sig_com"], placeholder=T["fr"]["sig_ph"], lines=3), lambda l: gr.update(label=T[l]["sig_com"], placeholder=T[l]["sig_ph"]))
            btn_pub = val(gr.Button(T["fr"]["sig_pub"], elem_classes="red"), "sig_pub")
            html_sig = gr.HTML()

    # --- Fenêtre « Demander de l'aide »
    with gr.Column(elem_id="aidemodal", elem_classes="overlay"):
        with gr.Column(elem_classes="mcard"):
            with gr.Row(elem_classes="hdr"):
                reg(gr.HTML(titre_modal("aide")("fr"), elem_classes="grow"), lambda l: gr.update(value=titre_modal("aide")(l)))
                x_aide = gr.Button("✕", elem_classes="x")
            urg = lambda l: f"<p class=card style='--c:#e11d48'><b>{T[l]['aide_urg']}</b></p>"
            reg(gr.HTML(urg("fr")), lambda l, urg=urg: gr.update(value=urg(l)))
            aide_zone = lab(gr.Dropdown(CHOIX_ZONES, value=ZONE0, label=T["fr"]["sig_zone"], filterable=True), "sig_zone")
            aide_tel = reg(gr.Textbox(label=T["fr"]["aide_tel"], placeholder="77 123 45 67", max_lines=1), lambda l: gr.update(label=T[l]["aide_tel"]))
            aide_desc = reg(gr.Textbox(label=T["fr"]["aide_desc"], placeholder=T["fr"]["aide_ph"], lines=3), lambda l: gr.update(label=T[l]["aide_desc"], placeholder=T[l]["aide_ph"]))
            btn_env = val(gr.Button(T["fr"]["aide_env"], elem_classes="red"), "aide_env")
            html_aide = gr.HTML()
            a_lat, a_lon, a_statut = gr.Number(elem_classes="cache"), gr.Number(elem_classes="cache"), gr.Textbox(elem_classes="cache")

    # --- Fenêtre « Mon compte »
    session = gr.State(None)
    with gr.Column(elem_id="cptmodal", elem_classes="overlay"):
        with gr.Column(elem_classes="mcard"):
            with gr.Row(elem_classes="hdr"):
                reg(gr.HTML(titre_modal("cpt_t")("fr"), elem_classes="grow"), lambda l: gr.update(value=titre_modal("cpt_t")(l)))
                x_cpt = gr.Button("✕", elem_classes="x")
            html_cpt = gr.HTML(etat_compte(None, "fr"))
            cpt_tel = lab(gr.Textbox(label=T["fr"]["cpt_tel"], max_lines=1), "cpt_tel")
            cpt_mdp = lab(gr.Textbox(label=T["fr"]["cpt_mdp"], type="password", max_lines=1), "cpt_mdp")
            btn_in = val(gr.Button(T["fr"]["cpt_in"], elem_classes="bigbtn"), "cpt_in")
            cpt_nom = lab(gr.Textbox(label=T["fr"]["cpt_nom"], max_lines=1), "cpt_nom")
            btn_new = val(gr.Button(T["fr"]["cpt_new"]), "cpt_new")
            btn_out = val(gr.Button(T["fr"]["cpt_out"], elem_classes="ghost"), "cpt_out")

    # --- Fenêtre « Alertes & notifications »
    with gr.Column(elem_id="alertmodal", elem_classes="overlay"):
        with gr.Column(elem_classes="mcard large"):
            with gr.Row(elem_classes="hdr"):
                reg(gr.HTML(titre_modal("alertes_t")("fr"), elem_classes="grow"), lambda l: gr.update(value=titre_modal("alertes_t")(l)))
                x_al = gr.Button("✕", elem_classes="x")
            html_alertes = gr.HTML()
            btn_tout = val(gr.Button(T["fr"]["tout_lu"]), "tout_lu")

    # --- Assistant Sunu (bouton flottant + fenêtre de discussion)
    with gr.Column(elem_id="chatpanel", elem_classes="chatpanel"):
        with gr.Row(elem_classes="hdr"):
            reg(gr.HTML(chat_titre("fr"), elem_classes="grow"), lambda l: gr.update(value=chat_titre(l)))
            x_chat = gr.Button("✕", elem_classes="x")
        try:
            bot = gr.Chatbot(type="messages", height=300, show_label=False, container=False, placeholder=T["fr"]["chat_hello"])
        except TypeError:  # Gradio 6 : « messages » est le seul format
            bot = gr.Chatbot(height=300, show_label=False, container=False, placeholder=T["fr"]["chat_hello"])
        reg(bot, lambda l: gr.update(placeholder=T[l]["chat_hello"]))
        with gr.Row(elem_classes="chips"):
            chips = [val(gr.Button(T["fr"][f"ch{i}"], elem_classes="chip", size="sm"), f"ch{i}") for i in (1, 2, 3)]
        with gr.Row(elem_classes="chatin"):
            msg = reg(gr.Textbox(placeholder=T["fr"]["chat_ph"], show_label=False, container=False, scale=6, lines=1), lambda l: gr.update(placeholder=T[l]["chat_ph"]))
            envoi = gr.Button("➤", elem_classes="send", scale=0)
    fab = gr.Button("💬  Sunu", elem_classes="fab")

    # --- Branchements
    ins, outs = [zone, sc, geo, lang], [html_verdict, html_kpis, html_carte, html_stats, html_alertes, btn_bell, n_nl]

    charge = demo.load(None, None, [lang], js=LOAD_JS)
    charge.then(maj_tout, ins, outs)
    gr.Timer(30).tick(maj_tout, ins, outs)
    n_nl.change(None, [n_nl], None, js=ALERT_JS)
    zone.change(maj_tout, ins, outs)
    zone.change(lambda z, l: (gr.update(value=z), liste_sig(z, l)), [zone, lang], [sig_zone, html_sig])
    sc.change(maj_tout, ins, outs)
    lang.change(lambda l: [f(l) for _, f in REG], lang, [c for c, _ in REG]).then(maj_tout, ins, outs)
    lang.change(None, lang, None, js=SAVE_LANG_JS)
    sig_zone.change(liste_sig, [sig_zone, lang], html_sig)

    for b in (btn_geo, btn_loc):  # géolocalisation du navigateur → quartier le plus proche
        b.click(None, None, [lat, lon, statut], js=GPS_JS).then(localiser, [lat, lon, statut, lang], [zone, geo]).then(maj_tout, ins, outs)
    btn_geo.click(None, None, None, js=fermer("accueil"))
    btn_man.click(None, None, None, js=fermer("accueil"))
    pick.change(choisir_carte, pick, [zone, pick])
    btn_theme.click(None, None, None, js=THEME_JS)
    btn_sig.click(None, None, None, js=ouvrir("sigmodal")).then(lambda z, l: (gr.update(value=z), liste_sig(z, l)), [zone, lang], [sig_zone, html_sig])
    x_sig.click(None, None, None, js=fermer("sigmodal"))
    btn_aide.click(None, None, None, js=ouvrir("aidemodal")).then(lambda z: (gr.update(value=z), ""), zone, [aide_zone, html_aide])
    x_aide.click(None, None, None, js=fermer("aidemodal"))
    btn_cpt.click(None, None, None, js=ouvrir("cptmodal")).then(etat_compte, [session, lang], html_cpt)
    x_cpt.click(None, None, None, js=fermer("cptmodal"))
    retour = [session, html_cpt, cpt_mdp]
    btn_in.click(se_connecter, [cpt_tel, cpt_mdp, lang], retour)
    cpt_mdp.submit(se_connecter, [cpt_tel, cpt_mdp, lang], retour)
    btn_new.click(creer_compte, [cpt_nom, cpt_tel, cpt_mdp, zone, lang], retour)
    btn_out.click(lambda l: (None, etat_compte(None, l), ""), lang, retour)
    btn_env.click(None, None, [a_lat, a_lon, a_statut], js=GPS_JS).then(demander_aide, [aide_zone, aide_tel, aide_desc, a_lat, a_lon, a_statut, lang, session], html_aide)
    btn_bell.click(None, None, None, js=ouvrir("alertmodal"))
    x_al.click(None, None, None, js=fermer("alertmodal"))
    btn_tout.click(marquer_tout, None, None).then(maj_tout, ins, outs)
    btn_pub.click(signaler, [sig_zone, sig_niv, sig_com, lang], [sig_com, html_sig]).then(None, None, None, js=fermer("sigmodal"))
    fab.click(None, None, None, js=BASCULE_CHAT)
    x_chat.click(None, None, None, js=BASCULE_CHAT)
    chat = [msg, bot, zone, lang, session]
    msg.submit(envoyer, chat, [bot, msg])
    envoi.click(envoyer, chat, [bot, msg])
    for i, b in enumerate(chips, 1):
        b.click(lambda h, z, l, s, i=i: suggestion(i, h, z, l, s), [bot, zone, lang, session], [bot, msg])

import connexion
connexion.ajouter(demo)
import alerte
alerte.ajouter(demo, zone, sc, lang, bot, mesure_zone, niveau, zones_connues, T)

if __name__ == "__main__":
    demo.launch(share="google.colab" in sys.modules)
