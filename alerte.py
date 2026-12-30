"""Alerte automatique : quand le quartier affiché passe au risque « Elevé », l'agent Sunu prévient l'utilisateur
(fenêtre rouge, sirène, notification du navigateur, message dans le chat).
Le texte est fixe (aucune IA ne le rédige). Dans app.py : alerte.ajouter(demo, zone, sc, lang, bot, mesure_zone, niveau, zones_connues, T)"""
from html import escape

import gradio as gr

# Wolof : traduction de travail, à faire relire
TXT = {
    "fr": {"titre": "Danger d'inondation", "mesure": "Eau : {e} cm (seuil {s} cm) · Pluie : {p} mm en 24 h", "ok": "J'ai compris",
           "simule": "Données simulées : ce n'est pas une alerte officielle."},
    "en": {"titre": "Flood danger", "mesure": "Water: {e} cm (threshold {s} cm) · Rain: {p} mm in 24 h", "ok": "I understand",
           "simule": "Simulated data: this is not an official alert."},
    "wo": {"titre": "Musibam mbënn", "mesure": "Ndox : {e} cm (dayo {s} cm) · Taw : {p} mm ci 24 waxtu", "ok": "Dégg naa",
           "simule": "Xibaar yu ñu defar la : du artu bu nga xam."},
}

# Côté navigateur : attend que l'utilisateur soit sur l'application, puis affiche l'alerte une seule fois
JS = """() => {
  if (window._alInit) return; window._alInit = true;
  const st = document.createElement('style');
  st.textContent = `#al-fond{position:fixed;inset:0;z-index:4000;display:flex;align-items:center;justify-content:center;padding:16px;background:rgba(127,29,29,.6)}
    #al-boite{max-width:460px;width:100%;background:#fff;border-radius:24px;padding:28px;text-align:center;border:4px solid #dc2626;animation:al-pulse 1s infinite alternate}
    #al-boite *{color:#0f172a;margin:8px 0}#al-boite h2{color:#b91c1c;font-size:1.5rem;font-weight:800}
    #al-boite button{background:#dc2626;color:#fff;border:0;border-radius:14px;padding:12px 28px;font-weight:700;cursor:pointer}
    @keyframes al-pulse{to{box-shadow:0 0 0 14px rgba(220,38,38,.35)}}`;
  document.head.appendChild(st);
  let son = null;
  document.addEventListener('click', () => {
    try { son = son || new AudioContext(); son.resume(); } catch (e) {}
    if ('Notification' in window && Notification.permission === 'default') Notification.requestPermission();
  });
  const sirene = () => {
    if (!son) return;
    const o = son.createOscillator(), g = son.createGain(), t = son.currentTime;
    g.gain.value = 0.2; o.connect(g); g.connect(son.destination);
    for (let i = 0; i < 6; i++) o.frequency.setValueAtTime(i % 2 ? 660 : 990, t + i * 0.35);
    o.start(); o.stop(t + 2.1);
  };
  const visible = (s) => { const e = document.querySelector(s); return !!e && e.getClientRects().length > 0; };
  setInterval(() => {
    const d = document.querySelector('#al-data'); let f = document.querySelector('#al-fond');
    if (!d || !d.dataset.cle) { window._alCle = null; if (f) f.remove(); return; }
    if (visible('#connexion') || visible('#cx-admin') || document.querySelector('#accueil.open')) { if (f) { f.remove(); window._alCle = null; } return; }
    const x = d.dataset, nouveau = x.cle !== window._alCle;
    if (!nouveau && !f) return;
    window._alCle = x.cle;
    if (!f) { f = document.createElement('div'); f.id = 'al-fond'; f.innerHTML = "<div id=al-boite role=alertdialog><h2></h2><p></p><p></p><p><small></small></p><button></button></div>"; document.body.appendChild(f); f.querySelector('button').onclick = () => f.remove(); }
    const q = f.querySelectorAll('h2, p, small, button');
    q[0].textContent = x.titre; q[1].textContent = x.conseil; q[2].textContent = x.mesure; q[4].textContent = x.note; q[5].textContent = x.ok;
    if (nouveau) {
      sirene();
      if ('Notification' in window && Notification.permission === 'granted') new Notification(x.titre, {body: x.conseil, tag: 'sunualert'});
    }
  }, 1000);
}"""


def ajouter(demo, zone, sc, lang, bot, mesure_zone, niveau, zones_connues, T):
    with demo:
        donnees = gr.HTML(elem_classes="cache")
        deja = gr.State(None)  # quartier pour lequel le message a déjà été écrit dans le chat

        def verifier(zid, scen, l, hist, vu):
            z = zones_connues().get(zid)
            if not z:
                return "", gr.update(), None
            m, _, _ = mesure_zone(zid, scen)
            if not m or niveau(m.get("water_level_cm"), m.get("alerte_level_cm"), m.get("precipitation_mm"))[0] != "Elevé":
                return "", gr.update(), None
            t = TXT[l]
            titre = f"⚠️ {t['titre']} : {z.get('quartier') or zid}"
            conseil = T[l]["c_Elevé"]
            mesure = t["mesure"].format(e=f"{m['water_level_cm']:g}", s=f"{m['alerte_level_cm']:g}", p=f"{m['precipitation_mm']:g}")
            note = "" if m.get("source") == "real" else t["simule"]
            attrs = dict(cle=zid, titre=titre, conseil=conseil, mesure=mesure, note=note, ok=t["ok"])
            html = "<span id=al-data " + " ".join(f'data-{k}="{escape(v)}"' for k, v in attrs.items()) + "></span>"
            if vu == zid:
                return html, gr.update(), vu
            message = f"**{titre}**\n\n{conseil}\n\n{mesure}" + (f"\n\n_{note}_" if note else "")
            return html, (hist or []) + [{"role": "assistant", "content": message}], zid

        entrees, sorties = [zone, sc, lang, bot, deja], [donnees, bot, deja]
        for evenement in (demo.load, zone.change, sc.change, lang.change, gr.Timer(10).tick):
            evenement(verifier, entrees, sorties, show_progress="hidden")
        demo.load(None, None, None, js=JS)
