"""Page de connexion SunuAlert (meme page que la version Streamlit), en Gradio.
Dans app.py :  import connexion ; connexion.ajouter(demo)"""
import time
from html import escape

import gradio as gr

import admin    # page administrateur (admin.py, comptes MySQL)
import comptes

X = {'en': {'atouts': [('🗺️', 'Risk map', 'Monitored neighborhoods, colored by risk level.'),
                   ('💬', 'Sunu assistant', 'Ask in French, Wolof or English.'),
                   ('📣', 'Reports', 'Residents say what they see on site.')],
        'comment': 'How does it work?',
        'conseils': ['Do not cross a flooded street.',
                     'Switch off power if water comes in.',
                     'Keep documents up high.',
                     'Keep children away from standing water.'],
        'etapes': ['Create your account in one minute.',
                   'Choose your neighborhood or share your location.',
                   'Check the risk and the advice.',
                   'Report the water you see: you help your neighbors.'],
        'intro': 'SunuAlert follows water levels and rainfall in your neighborhoods and tells you plainly '
                 'what the risk is and what to do.',
        'slogan': 'Stay ahead of the water, protect your family',
        'urgence': '🚒 Fire brigade: 18'},
 'fr': {'atouts': [('🗺️', 'Carte des risques', 'Les quartiers surveillés, colorés selon leur niveau.'),
                   ('💬', 'Assistant Sunu', 'Posez vos questions en français, wolof ou anglais.'),
                   ('📣', 'Signalements', "Les habitants disent ce qu'ils voient sur place.")],
        'comment': 'Comment ça marche ?',
        'conseils': ['Ne traversez pas une rue inondée.',
                     "Coupez le courant si l'eau entre.",
                     'Gardez vos documents en hauteur.',
                     'Éloignez les enfants des eaux stagnantes.'],
        'etapes': ['Créez votre compte en une minute.',
                   'Choisissez votre quartier ou partagez votre position.',
                   'Consultez le risque et les conseils.',
                   "Signalez l'eau que vous voyez : vous aidez vos voisins."],
        'intro': "SunuAlert suit le niveau d'eau et la pluie dans vos quartiers, vous dit simplement quel "
                 'est le risque et quoi faire.',
        'slogan': "Anticiper l'eau, protéger les familles",
        'urgence': '🚒 Sapeurs-pompiers : 18'},
 'wo': {'atouts': [('🗺️', 'Carte risques', 'Quartiers yi ñuy surveiller, ak seen couleur.'),
                   ('💬', 'Assistant Sunu', 'Laajal ci français, wolof walla anglais.'),
                   ('📣', 'Signalements', 'Waa dëkk bi wax li ñu gis.')],
        'comment': 'Naka lay doxee ?',
        'conseils': ['Bul jàll mbedd mu fees ak ndox.',
                     'Dagal courant bi su ndox mi duggee.',
                     'Denc say papiers fu kawe.',
                     'Moytulal xale yi ndox mi taa.'],
        'etapes': ['Créer sa compte ci benn minute.',
                   'Tànnal sa quartier walla nga partager sa position.',
                   'Xoolal risque bi ak conseils yi.',
                   'Signaler ndox mi nga gis : dimbali nga say dëkkandoo.'],
        'intro': "SunuAlert dafay topp niveau d'eau ak taw bi ci say quartiers, wax la risque bi ak li nga "
                 'wara def.',
        'slogan': 'Jiitu ndox mi, aar njaboot gi',
        'urgence': '🚒 Pompiers : 18'}}

TX = {'en': {'admin': 'Administration',
        'attente': 'To check',
        'bloque': 'Too many attempts. Wait a minute.',
        'choisir': 'Report to review',
        'connexion': 'Log in',
        'court': 'Password too short.',
        'creation': 'Create account',
        'cree': 'Account created. Log in.',
        'creer': 'Create my account',
        'different': 'Passwords do not match.',
        'e_email': 'Invalid email address.',
        'e_telephone': 'Invalid number (digits only, without dialling code).',
        'e_username': 'Username: 3 to 20 letters, digits, dot or _.',
        'email': 'Email',
        'existe': 'This username or email is already taken.',
        'indicatif': 'Dialling code',
        'liste': 'Recent reports',
        'mdp': 'Password (at least 8 characters)',
        'mdp2': 'Confirm password',
        'membres': 'Accounts',
        'nom': 'Last name',
        'ok': 'Confirmed',
        'pays': 'Country',
        'prenom': 'First name',
        'profil': 'My profile',
        'refus': 'Wrong username or password.',
        'rejeter': 'Reject',
        'sortir': 'Log out',
        'sous': 'Stay informed about flood risk near you.',
        'telephone': 'Phone number',
        'titre': 'Welcome to SunuAlert',
        'top': 'Most reported neighborhoods',
        'total': 'Reports',
        'username': 'Username',
        'valider': 'Confirm',
        'vide': 'Fill in all fields.'},
 'fr': {'admin': 'Administration',
        'attente': 'À vérifier',
        'bloque': "Trop d'essais. Attendez une minute.",
        'choisir': 'Signalement à traiter',
        'connexion': 'Se connecter',
        'court': 'Mot de passe trop court.',
        'creation': 'Créer un compte',
        'cree': 'Compte créé. Connectez-vous.',
        'creer': 'Créer mon compte',
        'different': 'Les deux mots de passe sont différents.',
        'e_email': 'Adresse email invalide.',
        'e_telephone': 'Numéro invalide (chiffres seulement, sans indicatif).',
        'e_username': "Nom d'utilisateur : 3 à 20 lettres, chiffres, point ou _.",
        'email': 'Email',
        'existe': "Ce nom d'utilisateur ou cet email est déjà pris.",
        'indicatif': 'Indicatif',
        'liste': 'Signalements récents',
        'mdp': 'Mot de passe (8 caractères minimum)',
        'mdp2': 'Confirmer le mot de passe',
        'membres': 'Comptes',
        'nom': 'Nom',
        'ok': 'Validés',
        'pays': 'Pays',
        'prenom': 'Prénom',
        'profil': 'Mon profil',
        'refus': "Nom d'utilisateur ou mot de passe incorrect.",
        'rejeter': 'Rejeter',
        'sortir': 'Se déconnecter',
        'sous': "Restez informé du risque d'inondation près de chez vous.",
        'telephone': 'Numéro de téléphone',
        'titre': 'Bienvenue sur SunuAlert',
        'top': 'Quartiers les plus signalés',
        'total': 'Signalements',
        'username': "Nom d'utilisateur",
        'valider': 'Valider',
        'vide': 'Remplissez tous les champs.'},
 'wo': {'admin': 'Administration',
        'attente': 'War a xool',
        'bloque': 'Jéem nga lu bari. Xaaral benn minute.',
        'choisir': 'Signalement bi nga bëgg xool',
        'connexion': 'Connecter',
        'court': 'Mot de passe bi gàtt na.',
        'creation': 'Créer compte',
        'cree': 'Compte bi sosu na. Connectéwul.',
        'creer': 'Créer sama compte',
        'different': 'Ñaari mot de passe yi bokkuñu.',
        'e_email': 'Email bi baaxul.',
        'e_telephone': 'Numéro bi baaxul (chiffres rek).',
        'e_username': "Nom d'utilisateur : 3 ba 20 lettres, chiffres, point walla _.",
        'email': 'Email',
        'existe': "Nom d'utilisateur walla email bi am na ku ko jël.",
        'indicatif': 'Indicatif',
        'liste': 'Signalements yu mujj',
        'mdp': 'Mot de passe (8 caractères)',
        'mdp2': 'Confirmal mot de passe',
        'membres': 'Comptes',
        'nom': 'Nom',
        'ok': 'Validé',
        'pays': 'Réew',
        'prenom': 'Prénom',
        'profil': 'Sama profil',
        'refus': "Nom d'utilisateur walla mot de passe bi baaxul.",
        'rejeter': 'Bañ',
        'sortir': 'Génn',
        'sous': 'Xamal risque inondation ci sa wet.',
        'telephone': 'Numéro téléphone',
        'titre': 'Dalal jàmm ci SunuAlert',
        'top': 'Quartiers yi gëna am signalements',
        'total': 'Signalements',
        'username': "Nom d'utilisateur",
        'valider': 'Valider',
        'vide': 'Fesalal champs yépp.'}}

CSS = """
#connexion,#cx-admin{position:fixed;inset:0;z-index:5000;overflow-y:auto;overflow-x:hidden;flex-wrap:nowrap!important;padding:40px max(16px,calc((100vw - 1180px)/2)) 70px;
 background:linear-gradient(160deg,#f7faff,#e8f1fc);color-scheme:light;
 --body-text-color:#0f172a;--block-label-text-color:#0f172a;--block-title-text-color:#0f172a;--block-background-fill:#fff;
 --input-background-fill:#f1f5fb;--border-color-primary:#dbe5f1;--background-fill-primary:#fff;--background-fill-secondary:#f4f8fd;--neutral-500:#64748b}
#connexion>*{flex:0 0 auto!important}
#cx-admin h1,#cx-admin h2,#cx-admin h3,#cx-admin p,#cx-admin label,#cx-admin span,#cx-admin td,#cx-admin th{color:#0f172a}
#cx-admin button.cx-bouton{background:#1d4ed8!important;color:#fff!important;border:0!important}
#connexion h1,#connexion h2,#connexion h3,#connexion h4,#connexion p,#connexion li,#connexion label,#connexion span{color:#0f172a}
.cx-fond{position:fixed;inset:0;pointer-events:none;overflow:hidden;background-image:linear-gradient(#2563eb10 1px,transparent 1px),linear-gradient(90deg,#2563eb10 1px,transparent 1px);background-size:90px 90px}
.cx-fond i{position:absolute;width:42vmax;height:42vmax;border-radius:50%;filter:blur(80px);opacity:.4;animation:cx-flotte 10s ease-in-out infinite alternate}
.cx-fond i:nth-child(1){background:#93c5fd;left:-10vmax;top:-10vmax}.cx-fond i:nth-child(2){background:#c4b5fd;right:-10vmax;top:10vmax;animation-duration:13s}.cx-fond i:nth-child(3){background:#67e8f9;left:30vw;bottom:-20vmax;animation-duration:16s}
.cx-vagues{position:fixed;left:0;right:0;bottom:0;height:36px;pointer-events:none;overflow:hidden}
.cx-vagues div{position:absolute;inset:0;width:200%;opacity:.18;animation:cx-vague 11s linear infinite;background:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1200 90' preserveAspectRatio='none'%3E%3Cpath d='M0 45 Q150 0 300 45 T600 45 T900 45 T1200 45 V90 H0Z' fill='%230ea5e9'/%3E%3C/svg%3E") repeat-x;background-size:50% 100%}
.cx-vagues div+div{top:20px;animation-duration:7s;animation-direction:reverse}
#connexion .cx-heros{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:26px 30px;border-radius:26px;margin-bottom:18px;background:linear-gradient(120deg,#1e3a8a,#2563eb,#06b6d4,#2563eb);background-size:300% 100%;animation:cx-coule 9s ease infinite,cx-entree .6s both;box-shadow:0 18px 40px #2563eb40}
#connexion .cx-heros h1,#connexion .cx-heros p{color:#fff}.cx-heros h1{font-size:2.2rem!important;font-weight:800!important;margin:0!important;line-height:1.25}.cx-heros p{margin:10px 0 0!important}.cx-heros>span{font-size:4rem;animation:cx-rebond 2.4s ease-in-out infinite}
.cx-grille{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px;margin:8px 0 18px}
.cx-carte{background:#fff;border:1px solid #dbe5f1;border-radius:20px;padding:18px;box-shadow:0 8px 24px #1e3a8a12;animation:cx-entree .6s both;transition:transform .25s,box-shadow .25s}
.cx-carte:hover{transform:translateY(-6px);box-shadow:0 18px 36px #2563eb30}.cx-carte b{font-size:2.1rem}.cx-carte h4{margin:4px 0!important}#connexion .cx-carte p{color:#475569;margin:0!important;font-size:.9rem}
.cx-etapes{padding-left:22px;list-style:decimal}.cx-etapes li{margin:8px 0;animation:cx-entree .6s both}
.cx-titre{text-align:center}.cx-titre h2{font-size:1.7rem!important;font-weight:800!important;margin:12px 0 6px!important}
#cx-droite{animation:cx-entree .6s both}
#cx-langue{background:transparent!important;border:0!important;box-shadow:none!important}
#cx-langue label{background:#fff;border:1px solid #dbe5f1}
#connexion button.cx-bouton{background:#1d4ed8!important;color:#fff!important;border:0!important;font-weight:700}
#connexion button.cx-bouton:hover{filter:brightness(1.1)}
#connexion button[role=tab]{color:#0f172a!important}#connexion button[role=tab][aria-selected=true]{color:#1d4ed8!important}
.cx-erreur,.cx-succes{padding:10px 14px;border-radius:12px;font-weight:700;text-align:center}
#connexion p.cx-erreur{color:#b91c1c;background:#fee2e2}#connexion p.cx-succes{color:#047857;background:#d1fae5}
.cx-bandeau{position:relative;overflow:hidden;white-space:nowrap;background:#0b1f4d;border-radius:99px;padding:10px 0;margin:18px 0}
.cx-bandeau div{display:inline-block;padding-left:100%;animation:cx-defile 28s linear infinite}#connexion .cx-bandeau div{color:#fff}
@keyframes cx-flotte{to{transform:translate(8vmax,6vmax) scale(1.2)}}@keyframes cx-vague{to{transform:translateX(-50%)}}@keyframes cx-entree{from{opacity:0;transform:translateY(24px)}}
@keyframes cx-coule{50%{background-position:100% 0}}@keyframes cx-rebond{50%{transform:translateY(-12px) rotate(6deg)}}@keyframes cx-defile{to{transform:translateX(-100%)}}
@media(max-width:700px){#connexion{padding-top:16px}.cx-heros>span{display:none}.cx-heros h1{font-size:1.6rem!important}}
"""

# Libellés propres à cette page
TX["fr"].update(onglet_admin="🔐 Admin", tel_admin="Numéro de téléphone de l'administrateur", entrer_admin="Se connecter en tant qu'admin")
TX["en"].update(onglet_admin="🔐 Admin", tel_admin="Administrator phone number", entrer_admin="Log in as admin")
TX["wo"].update(onglet_admin="🔐 Admin", tel_admin="Nimero telefonu admin bi", entrer_admin="Dugg ni admin", connexion="Dugg", creation="Ubbi kont",
                prenom="Tur", nom="Sant", email="Adresse email", username="Turu jëfandikukat", indicatif="Indicatif réew mi",
                telephone="Nimero telefon", mdp="Mot de passe (8 caractères walla lu ko ëpp)", mdp2="Bindaatal mot de passe bi",
                creer="Ubbi sama kont")

# Empêche la traduction automatique du navigateur (elle changeait « EN » en « FR »)
PAS_DE_TRADUCTION = "() => { const h = document.documentElement; h.lang = 'fr'; h.setAttribute('translate', 'no'); h.classList.add('notranslate'); }"
# « EN » est dessiné par le CSS : un traducteur ne peut pas le remplacer (page de connexion et application)
CSS += """
#cx-langue label:nth-of-type(3) span,.seg label:nth-of-type(3) span{font-size:0!important}
#cx-langue label:nth-of-type(3) span::after{content:"EN";font-size:14px}.seg label:nth-of-type(3) span::after{content:"EN";font-size:12px}
"""

# Wolof : traduction de travail, à faire relire par une personne qui parle bien le wolof
X["wo"] = {
    "slogan": "Jiitu ndox mi, aar njaboot gi",
    "intro": "SunuAlert dafay topp tolluwaayu ndox mi ak taw bi ci say gox, wax la risk bi ak li nga wara def.",
    "atouts": [("🗺️", "Kàrtu risk yi", "Gox yi ñuy topp, ku nekk ak sa melokaan."),
               ("💬", "Sunu, sa ndimbal", "Laajal ci farañse, wolof walla angale."),
               ("📣", "Yëgle yi", "Waa dëkk bi wax nañu li ñuy gis.")],
    "comment": "Naka lay doxee ?",
    "etapes": ["Ubbil sa kont ci benn simili.", "Tànnal sa gox walla nga joxe fi nga nekk.",
               "Xoolal risk bi ak ndigal yi.", "Yëglel ndox mi nga gis : dimbali nga say dëkkandoo."],
    "urgence": "🚒 Sapeurs-pompiers : 18",
    "conseils": ["Bul jàll mbedd mu ndox fees.", "Fayal kuraŋ bi su ndox mi duggee.",
                 "Dencal say kayit fu kawe.", "Soreel xale yi ak ndox mu taa."],
}
TX["wo"].update(
    titre="Dalal jàmm ci SunuAlert", sous="Xamal risku mbënn ci sa wet.", pays="Réew",
    vide="Fesalal boyet yépp.", e_username="Turu jëfandikukat : 3 ba 20 araf, chiffre, tomb walla _.",
    e_email="Adresse email bi baaxul.", e_telephone="Nimero bi baaxul (chiffre rekk, bul boole indicatif bi).",
    court="Mot de passe bi gàtt na.", different="Ñaari mot de passe yi bokkuñu.",
    existe="Turu jëfandikukat bi walla email bi, am na ku ko jël ba noppi.",
    cree="Sa kont sosu na. Duggal.", refus="Turu jëfandikukat bi walla mot de passe bi baaxul.",
    bloque="Jéem nga lu bari. Xaaral benn simili.")

_essais = {}  # nom d'utilisateur -> heures des échecs récents


def _gauche(l):
    t = X[l]
    cartes = "".join(f"<div class=cx-carte style='animation-delay:{i * .1}s'><b>{ico}</b><h4>{titre}</h4><p>{d}</p></div>"
                     for i, (ico, titre, d) in enumerate(t["atouts"]))
    etapes = "".join(f"<li>{e}</li>" for e in t["etapes"])
    return (f"<div class=cx-heros><div><h1>{t['slogan']}</h1><p>{t['intro']}</p></div><span>🌧️</span></div>"
            f"<div class=cx-grille>{cartes}</div><h3>{t['comment']}</h3><ol class=cx-etapes>{etapes}</ol>")


def _titre(l):
    return f"<div class=cx-titre><h2>{TX[l]['titre']}</h2><p>{TX[l]['sous']}</p></div>"


def _bandeau(l):
    return f"<div class=cx-bandeau><div>{' &nbsp;•&nbsp; '.join([X[l]['urgence']] + X[l]['conseils'])}</div></div>"


def ajouter(demo):
    """Ajoute la page de connexion par-dessus l'application ; elle disparaît une fois connecté."""
    t = TX["fr"]
    with demo:
        gr.HTML(f"<style>{CSS}</style>")  # hors des deux pages : reste chargé quand l'une est masquée
        with gr.Column(elem_id="connexion") as page:
            gr.HTML("<div class=cx-fond><i></i><i></i><i></i></div><div class=cx-vagues><div></div><div></div></div>")
            with gr.Row(equal_height=False):
                with gr.Column(scale=115, min_width=320):
                    gauche = gr.HTML(_gauche("fr"))
                with gr.Column(scale=100, min_width=320, elem_id="cx-droite"):
                    langue = gr.Radio([("FR", "fr"), ("WO", "wo"), ("EN", "en")], value="fr", show_label=False, container=False, elem_id="cx-langue")
                    titre = gr.HTML(_titre("fr"))
                    with gr.Tabs():
                        with gr.Tab(t["connexion"]) as onglet_in:
                            u = gr.Textbox(label=t["username"], max_lines=1)
                            p = gr.Textbox(label=t["mdp"], type="password", max_lines=1)
                            entrer = gr.Button(t["connexion"], elem_classes="cx-bouton")
                        with gr.Tab(t["creation"]) as onglet_up:
                            pays = gr.Dropdown(list(comptes.PAYS), value="Sénégal", label=t["pays"])
                            with gr.Row():
                                prenom = gr.Textbox(label=t["prenom"], max_lines=1, min_width=140)
                                nom = gr.Textbox(label=t["nom"], max_lines=1, min_width=140)
                            username = gr.Textbox(label=t["username"], max_lines=1)
                            email = gr.Textbox(label=t["email"], max_lines=1)
                            with gr.Row():
                                indicatif = gr.Textbox("+221", label=t["indicatif"], interactive=False, scale=1, min_width=90)
                                telephone = gr.Textbox(label=t["telephone"], max_lines=1, scale=3, min_width=180)
                            m1 = gr.Textbox(label=t["mdp"], type="password", max_lines=1)
                            m2 = gr.Textbox(label=t["mdp2"], type="password", max_lines=1)
                            creer = gr.Button(t["creer"], elem_classes="cx-bouton")
                        with gr.Tab(t["onglet_admin"]) as onglet_admin:
                            tel_a = gr.Textbox(label=t["tel_admin"], max_lines=1)
                            mdp_a = gr.Textbox(label=t["mdp"], type="password", max_lines=1)
                            entrer_a = gr.Button(t["entrer_admin"], elem_classes="cx-bouton")
                    message = gr.HTML()
            bandeau = gr.HTML(_bandeau("fr"))

        # ---------------- Page administrateur (affichée seulement à un compte admin)
        jeton = gr.State(None)
        with gr.Column(elem_id="cx-admin", visible=False) as page_admin:
            gr.Markdown("# SunuAlert — Administration")
            with gr.Row():
                rafraichir = gr.Button("Actualiser", elem_classes="cx-bouton")
                sortir = gr.Button("Se déconnecter")
            resume = gr.HTML()
            info = gr.Markdown()
            with gr.Tab("Demandes d'aide"):
                table_d = gr.Dataframe(headers=admin.COL_DEMANDES, interactive=False, wrap=True)
                choix_d = gr.Dropdown([], value=None, label="Demande à clôturer (N°)")
                clore = gr.Button("Marquer traitée", elem_classes="cx-bouton")
            with gr.Tab("Carte"):
                carte = gr.HTML()
            with gr.Tab("Signalements"):
                table_s = gr.Dataframe(headers=admin.COL_SIGNALEMENTS, interactive=False, wrap=True)
                choix_s = gr.Dropdown([], value=None, label="Signalement (N°)")
                with gr.Row():
                    valider = gr.Button("Valider", elem_classes="cx-bouton")
                    rejeter = gr.Button("Rejeter", variant="stop")
        listes = [table_d, choix_d, table_s, choix_s, carte, resume]

        def bloque(cle):
            _essais[cle] = [h for h in _essais.get(cle, []) if time.time() - h < 60]
            return len(_essais[cle]) >= 5

        def connecter(nom_u, mdp, l):
            """Habitant : renvoie (page citoyenne, message, mot de passe)."""
            cle = (nom_u or "").strip().lower()
            if bloque(cle):
                return gr.update(), f"<p class=cx-erreur>{TX[l]['bloque']}</p>", ""
            if not comptes.verifier_connexion(nom_u, mdp):
                _essais[cle].append(time.time())
                return gr.update(), f"<p class=cx-erreur>{TX[l]['refus']}</p>", ""
            _essais.pop(cle, None)
            return gr.update(visible=False), "", ""

        def connecter_admin(telephone_a, mdp, l):
            """Admin (compte MySQL, vérifié par l'API) : renvoie (connexion, message, mot de passe, page admin, jeton)."""
            def reste(message):
                return gr.update(), message, "", gr.update(), None

            numero = (telephone_a or "").replace(" ", "").removeprefix("+221")
            cle = "admin " + numero
            if bloque(cle):
                return reste(f"<p class=cx-erreur>{TX[l]['bloque']}</p>")
            j, erreur = admin.connecter(numero, mdp)[:2]
            if j:
                _essais.pop(cle, None)
                return gr.update(visible=False), "", "", gr.update(visible=True), j
            _essais[cle].append(time.time())
            if l == "wo" and "administrateur" in erreur:
                erreur = "Kont bii du kontu administrateur."
            return reste(f"<p class=cx-erreur>{escape(erreur)}</p>")

        def inscrire(*valeurs):
            *v, l = valeurs
            err = comptes.creer_compte(*v)
            if err:
                cle = "e_" + err if "e_" + err in TX[l] else err
                return f"<p class=cx-erreur>{escape(TX[l].get(cle, cle))}</p>"
            return f"<p class=cx-succes>{TX[l]['cree']}</p>"

        def traduire(l):
            t = TX[l]
            champs = ("username", "mdp", "pays", "prenom", "nom", "username", "email", "indicatif", "telephone", "mdp", "mdp2")
            return ([_gauche(l), _titre(l), _bandeau(l), ""] + [gr.update(label=t[k]) for k in champs]
                    + [gr.update(value=t["connexion"]), gr.update(value=t["creer"]),
                       gr.update(label=t["connexion"]), gr.update(label=t["creation"]),
                       gr.update(label=t["onglet_admin"]), gr.update(label=t["tel_admin"]), gr.update(label=t["mdp"]),
                       gr.update(value=t["entrer_admin"])])

        for evenement in (entrer.click, p.submit):
            evenement(connecter, [u, p, langue], [page, message, p])
        for evenement in (entrer_a.click, mdp_a.submit):
            (evenement(connecter_admin, [tel_a, mdp_a, langue], [page, message, mdp_a, page_admin, jeton])
             .then(admin.actualiser, jeton, listes))
        rafraichir.click(admin.actualiser, jeton, listes)
        gr.Timer(15).tick(admin.actualiser, jeton, listes)
        clore.click(admin.traiter, [jeton, choix_d], info).then(admin.actualiser, jeton, listes)
        valider.click(admin.decider("valide"), [jeton, choix_s], info).then(admin.actualiser, jeton, listes)
        rejeter.click(admin.decider("rejete"), [jeton, choix_s], info).then(admin.actualiser, jeton, listes)
        sortir.click(lambda: (None, gr.update(visible=True), gr.update(visible=False), "", "", "", None, None, "", ""),
                     None, [jeton, page, page_admin, u, tel_a, info, table_d, table_s, carte, resume])
        demo.load(None, None, None, js=PAS_DE_TRADUCTION)
        creer.click(inscrire, [prenom, nom, username, email, pays, telephone, m1, m2, langue], message)
        pays.change(lambda x: comptes.PAYS.get(x, ""), pays, indicatif)
        langue.change(traduire, langue, [gauche, titre, bandeau, message, u, p, pays, prenom, nom, username, email,
                                         indicatif, telephone, m1, m2, entrer, creer, onglet_in, onglet_up, onglet_admin, tel_a, mdp_a, entrer_a])